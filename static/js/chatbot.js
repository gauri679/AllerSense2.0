document.addEventListener("DOMContentLoaded", () => {
    const chatConfig = window.allerSenseChat;
    const form = document.getElementById("chatForm");
    const questionInput = document.getElementById("chatQuestion");
    const messagesContainer = document.getElementById("chatMessages");
    const statusLabel = document.getElementById("chatStatus");

    if (!chatConfig || !form || !questionInput || !messagesContainer) {
        return;
    }

    function createMessage(role, content) {
        const wrapper = document.createElement("div");
        wrapper.className = `chat-message chat-message-${role}`;

        const roleLabel = document.createElement("span");
        roleLabel.className = "chat-role";
        roleLabel.textContent = role === "user" ? "You" : "Assistant";

        const paragraph = document.createElement("p");
        paragraph.textContent = content;

        wrapper.appendChild(roleLabel);
        wrapper.appendChild(paragraph);
        return wrapper;
    }

    function appendMessage(role, content) {
        const emptyState = document.getElementById("chatEmptyState");
        if (emptyState) {
            emptyState.remove();
        }

        messagesContainer.appendChild(createMessage(role, content));
        messagesContainer.scrollTop = messagesContainer.scrollHeight;
    }

    form.addEventListener("submit", async (event) => {
        event.preventDefault();

        const question = questionInput.value.trim();
        if (!question) {
            statusLabel.textContent = "Please type a question first.";
            return;
        }

        appendMessage("user", question);
        questionInput.value = "";
        statusLabel.textContent = "Thinking...";

        try {
            const response = await fetch(chatConfig.endpoint, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                },
                body: JSON.stringify({ question }),
            });

            const data = await response.json();
            appendMessage("assistant", data.answer || "No response was generated.");
            statusLabel.textContent = data.ok ? "Answer ready." : "Assistant needs attention.";
        } catch (error) {
            appendMessage(
                "assistant",
                "The assistant could not respond right now. Please try again in a moment."
            );
            statusLabel.textContent = "Connection problem.";
        }
    });
});
