
const input = document.getElementById("userInput");
const messages = document.getElementById("messages");
const welcomeScreen = document.getElementById("welcomeScreen");
const sendBtn = document.getElementById("sendBtn");

async function sendMessage() {

    const message = input.value.trim();

    if (!message || sendBtn.disabled) return;

    welcomeScreen.style.display = "none";

    addMessage(message, "user");

    input.value = "";
    input.style.height = "auto";

    sendBtn.disabled = true;

    const loading = addLoading();

    try {

        const response = await fetch("/chat", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                message: message
            })
        });

        if (!response.ok) {
            throw new Error("Server error: " + response.status);
        }

        const data = await response.json();

        loading.remove();

        if (data.status === "success") {
            addMessage(data.response, "assistant");
        } else {
            addMessage("Error: " + data.response, "assistant");
        }

    } catch (error) {

        loading.remove();

        addMessage(
            "Unable to connect to the assistant. Please check that the backend server is running.\n" + error.message,
            "assistant"
        );

    } finally {

        sendBtn.disabled = false;
        input.focus();

    }
}


function addMessage(text, role) {

    const message = document.createElement("div");

    message.className =
        role === "user"
            ? "message user-message"
            : "message";

    const avatar = document.createElement("div");
    avatar.className =
        role === "user"
            ? "message-avatar user-avatar"
            : "message-avatar bot-avatar";

    const icon = document.createElement("i");
    icon.className =
        role === "user"
            ? "fa-solid fa-user"
            : "fa-solid fa-robot";

    avatar.appendChild(icon);

    const content = document.createElement("div");
    content.className = "message-content";

    // Use textContent to display assistant output safely.
    content.textContent = text;

    message.appendChild(avatar);
    message.appendChild(content);

    messages.appendChild(message);

    scrollToBottom();
}


function addLoading() {

    const loading = document.createElement("div");
    loading.className = "message";

    const avatar = document.createElement("div");
    avatar.className = "message-avatar bot-avatar";
    avatar.innerHTML = '<i class="fa-solid fa-robot"></i>';

    const content = document.createElement("div");
    content.className = "message-content";
    content.textContent = "Thinking...";

    loading.appendChild(avatar);
    loading.appendChild(content);

    messages.appendChild(loading);

    scrollToBottom();

    return loading;
}


function useSuggestion(message) {

    input.value = message;
    sendMessage();

}


function newChat() {

    messages.innerHTML = "";
    welcomeScreen.style.display = "block";

    input.value = "";
    input.focus();

}


function handleKey(event) {

    if (event.key === "Enter" && !event.shiftKey) {

        event.preventDefault();
        sendMessage();

    }

}


input.addEventListener("input", () => {

    input.style.height = "auto";

    input.style.height =
        Math.min(input.scrollHeight, 130) + "px";

});


function scrollToBottom() {

    const chatArea = document.getElementById("chatArea");

    chatArea.scrollTop = chatArea.scrollHeight;

}
