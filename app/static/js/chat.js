/* Tax Saving Assistant - Phase 6 AI Chat Client
 * Security: Renders all user and AI text strictly via textContent (never innerHTML).
 */

document.addEventListener("DOMContentLoaded", () => {
    const app = document.getElementById("chatApp");
    if (!app) {
        return;
    }

    const csrfToken = app.dataset.csrfToken || "";
    const chatUrl = app.dataset.chatUrl || "/assistant/chat";
    const newConvUrl = app.dataset.newConvUrl || "/assistant/conversations";
    const maxLen = Number(app.dataset.maxLength || 1500);
    let activeConvId = app.dataset.activeConvId ? Number(app.dataset.activeConvId) : null;

    const messagesEl = document.getElementById("chatMessages");
    const convListEl = document.getElementById("conversationList");
    const activeTitleEl = document.getElementById("activeConvTitle");
    const form = document.getElementById("chatForm");
    const input = document.getElementById("chatInput");
    const sendBtn = document.getElementById("chatSendBtn");
    const charCounter = document.getElementById("charCounter");
    const typingEl = document.getElementById("chatTypingIndicator");
    const errorEl = document.getElementById("chatErrorBanner");
    const newBtn = document.getElementById("newConversationBtn");
    const clearBtn = document.getElementById("clearConversationBtn");
    const useMyDataToggle = document.getElementById("useMyDataToggle");
    const statusIndicator = document.getElementById("aiStatusIndicator");

    const showError = (msg) => {
        if (!errorEl) return;
        errorEl.textContent = msg;
        errorEl.classList.remove("is-hidden");
    };

    const clearError = () => {
        if (!errorEl) return;
        errorEl.textContent = "";
        errorEl.classList.add("is-hidden");
    };

    const scrollToBottom = () => {
        messagesEl.scrollTop = messagesEl.scrollHeight;
    };

    const setBusy = (busy) => {
        sendBtn.disabled = busy;
        input.disabled = busy;
        typingEl.classList.toggle("is-hidden", !busy);
        if (busy) {
            scrollToBottom();
        }
    };

    const removeWelcome = () => {
        const welcome = document.getElementById("chatWelcome");
        if (welcome) {
            welcome.remove();
        }
    };

    const appendBubble = (role, text, meta, sources, recommendations) => {
        removeWelcome();
        const bubble = document.createElement("div");
        bubble.className = `chat-bubble chat-bubble-${role === "user" ? "user" : "assistant"}`;

        const metaEl = document.createElement("div");
        metaEl.className = "chat-bubble-meta";
        metaEl.textContent = `${role === "user" ? "You" : "Tax Saving Assistant"} · ${meta || "Just now"}`;
        bubble.appendChild(metaEl);

        const bodyEl = document.createElement("div");
        bodyEl.className = "chat-bubble-text";
        bodyEl.textContent = text;
        bubble.appendChild(bodyEl);

        if (role === "assistant" && Array.isArray(sources) && sources.length > 0) {
            const srcWrap = document.createElement("div");
            srcWrap.className = "chat-sources";
            const label = document.createElement("span");
            label.className = "sources-label";
            label.textContent = "Verified Sources:";
            srcWrap.appendChild(label);

            sources.forEach((src) => {
                if (!src || !src.url) return;
                const a = document.createElement("a");
                a.href = src.url;
                a.target = "_blank";
                a.rel = "noopener noreferrer";
                a.className = "source-chip";
                a.textContent = src.section || src.title || "Source";
                srcWrap.appendChild(a);
            });
            bubble.appendChild(srcWrap);
        }

        if (role === "assistant" && Array.isArray(recommendations) && recommendations.length > 0) {
            const recBox = document.createElement("div");
            recBox.className = "chat-recs";
            const recTitle = document.createElement("strong");
            recTitle.className = "sources-label";
            recTitle.textContent = "Deterministic Optimisation Figures (Phase 5 Engine):";
            recBox.appendChild(recTitle);

            recommendations.forEach((rec) => {
                const line = document.createElement("div");
                line.className = "chat-rec-item";
                line.textContent = `${rec.section} (${String(rec.regime).toUpperCase()}): Up to ${rec.additional_amount} unused · Est. reduction ${rec.estimated_tax_reduction}`;
                recBox.appendChild(line);
            });
            bubble.appendChild(recBox);
        }

        messagesEl.appendChild(bubble);
        scrollToBottom();
    };

    const ensureSidebarItem = (convId, title) => {
        const empty = document.getElementById("sidebarEmpty");
        if (empty) {
            empty.remove();
        }
        let item = convListEl.querySelector(`.sidebar-item[data-conv-id="${convId}"]`);
        if (!item) {
            item = document.createElement("div");
            item.className = "sidebar-item";
            item.dataset.convId = String(convId);

            const loadBtn = document.createElement("button");
            loadBtn.type = "button";
            loadBtn.className = "sidebar-link";
            loadBtn.dataset.loadConv = String(convId);
            loadBtn.textContent = title;

            const delBtn = document.createElement("button");
            delBtn.type = "button";
            delBtn.className = "sidebar-delete";
            delBtn.dataset.deleteConv = String(convId);
            delBtn.setAttribute("aria-label", "Delete conversation");
            delBtn.textContent = "×";

            item.appendChild(loadBtn);
            item.appendChild(delBtn);
            convListEl.prepend(item);
        } else {
            const link = item.querySelector(".sidebar-link");
            if (link && title) {
                link.textContent = title;
            }
        }
        convListEl.querySelectorAll(".sidebar-item").forEach((el) => {
            el.classList.toggle("is-active", Number(el.dataset.convId) === convId);
        });
    };

    const sendMessage = async (text) => {
        clearError();
        const trimmed = (text || "").trim();
        if (!trimmed) {
            showError("Please enter a tax question before sending.");
            return;
        }
        if (trimmed.length > maxLen) {
            showError(`Message is too long (maximum ${maxLen} characters).`);
            return;
        }

        setBusy(true);
        try {
            const response = await fetch(chatUrl, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "X-CSRFToken": csrfToken,
                },
                body: JSON.stringify({
                    message: trimmed,
                    conversation_id: activeConvId,
                    use_my_data: useMyDataToggle ? useMyDataToggle.checked : true,
                }),
            });
            const data = await response.json();
            if (!response.ok) {
                showError(data.error || "Unable to generate a response right now.");
                return;
            }

            activeConvId = data.conversation_id;
            app.dataset.activeConvId = String(activeConvId);
            activeTitleEl.textContent = data.conversation_title;
            ensureSidebarItem(activeConvId, data.conversation_title);

            appendBubble("user", data.user_message.content, data.user_message.created_at, [], []);
            appendBubble(
                "assistant",
                data.message.content,
                data.message.created_at,
                data.message.sources,
                data.recommendations
            );
            input.value = "";
            if (charCounter) {
                charCounter.textContent = `0 / ${maxLen}`;
            }
        } catch {
            showError("Network error communicating with the assistant server.");
        } finally {
            setBusy(false);
            input.focus();
        }
    };

    const loadStatus = async () => {
        if (!statusIndicator) return;
        const url = statusIndicator.dataset.statusUrl;
        const textEl = statusIndicator.querySelector(".status-text");
        try {
            const resp = await fetch(url, { headers: { Accept: "application/json" } });
            const data = await resp.json();
            statusIndicator.classList.remove("is-healthy", "is-error");
            if (data.available) {
                statusIndicator.classList.add("is-healthy");
                textEl.textContent = `Ollama Ready · ${data.model}`;
            } else {
                statusIndicator.classList.add("is-error");
                textEl.textContent = data.reason || "AI Unavailable";
            }
        } catch {
            statusIndicator.classList.add("is-error");
            textEl.textContent = "Status Unavailable";
        }
    };

    // Event bindings
    form.addEventListener("submit", (event) => {
        event.preventDefault();
        sendMessage(input.value);
    });

    input.addEventListener("input", () => {
        if (charCounter) {
            charCounter.textContent = `${input.value.length} / ${maxLen}`;
        }
    });

    input.addEventListener("keydown", (event) => {
        if (event.key === "Enter" && !event.shiftKey) {
            event.preventDefault();
            sendMessage(input.value);
        }
    });

    document.querySelectorAll("[data-suggested-question]").forEach((btn) => {
        btn.addEventListener("click", () => {
            sendMessage(btn.dataset.suggestedQuestion);
        });
    });

    if (newBtn) {
        newBtn.addEventListener("click", async () => {
            clearError();
            try {
                const resp = await fetch(newConvUrl, {
                    method: "POST",
                    headers: { "X-CSRFToken": csrfToken },
                });
                const data = await resp.json();
                if (resp.ok) {
                    window.location.href = `/assistant?c=${data.id}`;
                } else {
                    showError(data.error || "Unable to create a new conversation.");
                }
            } catch {
                showError("Unable to create a new conversation.");
            }
        });
    }

    if (clearBtn) {
        clearBtn.addEventListener("click", async () => {
            clearError();
            if (!activeConvId) {
                return;
            }
            if (!window.confirm("Clear all messages in this conversation?")) {
                return;
            }
            try {
                const resp = await fetch(`/assistant/conversations/${activeConvId}/clear`, {
                    method: "POST",
                    headers: { "X-CSRFToken": csrfToken },
                });
                if (resp.ok) {
                    window.location.href = `/assistant?c=${activeConvId}`;
                } else {
                    showError("Unable to clear conversation.");
                }
            } catch {
                showError("Unable to clear conversation.");
            }
        });
    }

    convListEl.addEventListener("click", async (event) => {
        const loadTarget = event.target.closest("[data-load-conv]");
        if (loadTarget) {
            window.location.href = `/assistant?c=${loadTarget.dataset.loadConv}`;
            return;
        }
        const delTarget = event.target.closest("[data-delete-conv]");
        if (delTarget) {
            const id = Number(delTarget.dataset.deleteConv);
            if (!window.confirm("Delete this conversation permanently?")) {
                return;
            }
            try {
                const resp = await fetch(`/assistant/conversations/${id}/delete`, {
                    method: "POST",
                    headers: { "X-CSRFToken": csrfToken },
                });
                if (resp.ok) {
                    if (id === activeConvId) {
                        window.location.href = "/assistant";
                    } else {
                        const row = delTarget.closest(".sidebar-item");
                        if (row) row.remove();
                    }
                } else {
                    showError("Unable to delete conversation.");
                }
            } catch {
                showError("Unable to delete conversation.");
            }
        }
    });

    scrollToBottom();
    loadStatus();
});
