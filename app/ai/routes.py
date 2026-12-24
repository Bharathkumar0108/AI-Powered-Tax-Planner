"""Routes for the AI-Powered Tax Assistant chatbot and conversation history."""

import json
from datetime import datetime, timezone

from flask import Blueprint, abort, current_app, jsonify, render_template, request
from flask_login import current_user, login_required

from app.ai.context_builder import build_personal_tax_context
from app.ai.retriever import retrieve_relevant_knowledge
from app.ai.service import (
    AIConfigurationError,
    AIModelUnavailableError,
    AIServiceError,
    AITimeoutError,
    AIUnavailableError,
    SlidingWindowRateLimiter,
    build_rag_user_prompt,
    get_ai_provider,
    sanitize_user_message,
)
from app.models import ChatMessage, Conversation, db

ai_bp = Blueprint("ai", __name__, url_prefix="/assistant")
rate_limiter = SlidingWindowRateLimiter()

SUGGESTED_QUESTIONS = (
    "Explain the difference between Old and New Tax Regimes.",
    "What is Section 80C?",
    "How does Section 80D work?",
    "Am I eligible for an NPS deduction?",
    "Why is the New Regime better in my calculation?",
    "How can I reduce my taxable income legally?",
)


def _get_owned_conversation_or_error(conv_id: int) -> Conversation:
    conv = db.session.get(Conversation, conv_id)
    if conv is None:
        abort(404)
    if conv.user_id != current_user.id:
        abort(403)
    return conv


def _make_title(message: str) -> str:
    clean = " ".join(message.split())
    return (clean[:57] + "...") if len(clean) > 60 else (clean or "New Tax Conversation")


@ai_bp.route("")
@login_required
def assistant():
    """Render the AI Tax Assistant chat interface."""
    conversations = (
        Conversation.query.filter_by(user_id=current_user.id)
        .order_by(Conversation.updated_at.desc(), Conversation.id.desc())
        .all()
    )
    active_conv_id = request.args.get("c", type=int)
    active_conv = None
    messages = []

    if active_conv_id is not None:
        candidate = db.session.get(Conversation, active_conv_id)
        if candidate is None:
            abort(404)
        if candidate.user_id != current_user.id:
            abort(403)
        active_conv = candidate
    elif conversations:
        active_conv = conversations[0]

    if active_conv is not None:
        messages = active_conv.messages.all()

    return render_template(
        "ai/chat.html",
        conversations=conversations,
        active_conv=active_conv,
        messages=messages,
        suggested_questions=SUGGESTED_QUESTIONS,
        max_message_length=current_app.config.get("AI_MAX_MESSAGE_LENGTH", 1500),
        configured_model=current_app.config.get("OLLAMA_MODEL", "llama3.2:3b"),
        configured_provider=current_app.config.get("AI_PROVIDER", "ollama"),
    )


@ai_bp.route("/status")
@login_required
def status():
    """Check whether the configured AI provider and model are reachable."""
    try:
        provider = get_ai_provider(current_app.config)
        return jsonify(provider.health_check()), 200
    except AIConfigurationError as exc:
        return jsonify({"available": False, "reason": str(exc)}), 200


@ai_bp.route("/conversations", methods=["POST"])
@login_required
def create_conversation():
    """Create a new private conversation owned by the current user."""
    conv = Conversation(user_id=current_user.id, title="New Tax Conversation")
    db.session.add(conv)
    db.session.commit()
    return jsonify({"id": conv.id, "title": conv.title}), 201


@ai_bp.route("/conversations/<int:conv_id>", methods=["GET"])
@login_required
def get_conversation(conv_id: int):
    """Fetch messages inside a conversation strictly owned by current_user."""
    conv = _get_owned_conversation_or_error(conv_id)
    return jsonify(
        {
            "id": conv.id,
            "title": conv.title,
            "messages": [m.to_dict() for m in conv.messages.all()],
        }
    ), 200


@ai_bp.route("/conversations/<int:conv_id>/clear", methods=["POST"])
@login_required
def clear_conversation(conv_id: int):
    """Clear all messages inside an owned conversation."""
    conv = _get_owned_conversation_or_error(conv_id)
    ChatMessage.query.filter_by(conversation_id=conv.id, user_id=current_user.id).delete()
    conv.title = "New Tax Conversation"
    conv.updated_at = datetime.now(timezone.utc)
    db.session.commit()
    return jsonify({"status": "cleared", "id": conv.id}), 200


@ai_bp.route("/conversations/<int:conv_id>/delete", methods=["POST"])
@login_required
def delete_conversation(conv_id: int):
    """Delete an owned conversation and its messages."""
    conv = _get_owned_conversation_or_error(conv_id)
    db.session.delete(conv)
    db.session.commit()
    return jsonify({"status": "deleted", "id": conv_id}), 200


@ai_bp.route("/chat", methods=["POST"])
@login_required
def chat():
    """Validate input, run local RAG + optional deterministic context, and call AI provider."""
    max_req = int(current_app.config.get("AI_RATE_LIMIT_REQUESTS", 15))
    window_sec = int(current_app.config.get("AI_RATE_LIMIT_WINDOW_SECONDS", 60))
    if not rate_limiter.allow(current_user.id, max_req, window_sec):
        return (
            jsonify({"error": "Rate limit reached. Please wait a moment before sending another message."}),
            429,
        )

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Invalid JSON request body."}), 400

    raw_message = payload.get("message", "")
    if not isinstance(raw_message, str):
        return jsonify({"error": "Message must be text."}), 400

    message = sanitize_user_message(raw_message)
    if not message:
        return jsonify({"error": "Please enter a tax question before sending."}), 400

    max_len = int(current_app.config.get("AI_MAX_MESSAGE_LENGTH", 1500))
    if len(message) > max_len:
        return (
            jsonify({"error": f"Message is too long (maximum {max_len} characters)."}),
            400,
        )

    use_my_data = bool(payload.get("use_my_data", False))
    conv_id = payload.get("conversation_id")

    conv: Conversation | None = None
    recent_history: list[dict] = []
    if conv_id is not None:
        try:
            conv_id_int = int(conv_id)
        except (TypeError, ValueError):
            return jsonify({"error": "Invalid conversation ID."}), 400
        conv = _get_owned_conversation_or_error(conv_id_int)
        recent_history = [
            {"role": m.role, "content": m.content}
            for m in conv.messages.order_by(ChatMessage.id.asc()).all()
        ]

    # 1. Local RAG retrieval from verified FY 2025-26 knowledge base
    retrieval = retrieve_relevant_knowledge(message, top_k=4)

    # 2. Optional anonymized deterministic user context (consent-gated)
    personal_context = None
    recommendations = []
    warnings = []
    personalized_used = False
    if use_my_data:
        p_ctx = build_personal_tax_context(current_user.id)
        personal_context = p_ctx.context_text
        personalized_used = p_ctx.has_income_data
        recommendations = p_ctx.recommendations if retrieval.is_personal_query else []
        warnings = p_ctx.warnings if retrieval.is_personal_query else []

    prompt = build_rag_user_prompt(
        question=message,
        knowledge_context=retrieval.context_text,
        personal_context=personal_context,
    )

    try:
        provider = get_ai_provider(current_app.config)
        reply_text = provider.generate(prompt, history=recent_history)
    except AITimeoutError as exc:
        return jsonify({"error": str(exc), "code": "timeout"}), 504
    except (AIUnavailableError, AIModelUnavailableError) as exc:
        return jsonify({"error": str(exc), "code": "unavailable"}), 503
    except AIConfigurationError as exc:
        return jsonify({"error": str(exc), "code": "config_error"}), 500
    except AIServiceError as exc:
        return jsonify({"error": str(exc), "code": "service_error"}), 502

    # Persist conversation and messages only after generation succeeds so SQLite
    # never holds a write lock during slow Ollama inference.
    if conv is None:
        conv = Conversation(user_id=current_user.id, title=_make_title(message))
        db.session.add(conv)
        db.session.flush()
    elif conv.messages.count() == 0 and conv.title == "New Tax Conversation":
        conv.title = _make_title(message)

    user_msg = ChatMessage(
        conversation_id=conv.id,
        user_id=current_user.id,
        role="user",
        content=message,
    )
    assistant_msg = ChatMessage(
        conversation_id=conv.id,
        user_id=current_user.id,
        role="assistant",
        content=reply_text,
        sources_json=json.dumps(retrieval.sources),
    )
    conv.updated_at = datetime.now(timezone.utc)

    db.session.add(user_msg)
    db.session.add(assistant_msg)
    db.session.commit()

    return (
        jsonify(
            {
                "conversation_id": conv.id,
                "conversation_title": conv.title,
                "user_message": user_msg.to_dict(),
                "message": assistant_msg.to_dict(),
                "personalized_used": personalized_used,
                "recommendations": recommendations,
                "warnings": warnings,
            }
        ),
        200,
    )
