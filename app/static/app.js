const messagesEl = document.getElementById("messages");
const schemaSelect = document.getElementById("schemaSelect");
const schemaHint = document.getElementById("schemaHint");
const chatForm = document.getElementById("chatForm");
const messageInput = document.getElementById("messageInput");
const fileInput = document.getElementById("fileInput");
const fileLabel = document.getElementById("fileLabel");
const statusEl = document.getElementById("status");
const sendButton = document.getElementById("sendButton");
const autofixToggle = document.getElementById("autofixToggle");

let schemas = [];

function setStatus(text, kind = "") {
  statusEl.textContent = text;
  statusEl.className = `status ${kind}`.trim();
}

function appendDownloads(bubble, artifactId) {
  if (!artifactId) {
    return;
  }
  const row = document.createElement("div");
  row.className = "download-row";

  const links = [
    ["Corrected Excel", `/api/download/${artifactId}.xlsx`],
    ["JSON data", `/api/download/${artifactId}.json`],
    ["Validation report", `/api/download/${artifactId}.report.json`],
  ];

  for (const [label, href] of links) {
    const anchor = document.createElement("a");
    anchor.className = "download-link";
    anchor.href = href;
    anchor.textContent = label;
    anchor.setAttribute("download", "");
    row.appendChild(anchor);
  }
  bubble.appendChild(row);
}

function appendBubble(role, content, meta = {}) {
  const bubble = document.createElement("div");
  bubble.className = `bubble ${role}`;

  const label = document.createElement("span");
  label.className = "meta";
  label.textContent = role === "user" ? "You" : "SchemaCheck";
  bubble.appendChild(label);

  const body = document.createElement("div");
  body.textContent = content;
  bubble.appendChild(body);

  if (Array.isArray(meta.json_preview) && meta.json_preview.length) {
    const pre = document.createElement("pre");
    pre.className = "json-block";
    pre.textContent = JSON.stringify(meta.json_preview.slice(0, 20), null, 2);
    bubble.appendChild(pre);
  }

  appendDownloads(bubble, meta.artifact_id);
  messagesEl.appendChild(bubble);
  messagesEl.scrollTop = messagesEl.scrollHeight;
}

async function loadSchemas() {
  const response = await fetch("/api/schemas");
  if (!response.ok) {
    throw new Error("Could not load schemas");
  }
  schemas = await response.json();
  schemaSelect.innerHTML = "";
  for (const schema of schemas) {
    const option = document.createElement("option");
    option.value = schema.id;
    option.textContent = schema.name;
    schemaSelect.appendChild(option);
  }
  updateSchemaHint();
}

function updateSchemaHint() {
  const selected = schemas.find((item) => item.id === schemaSelect.value);
  if (!selected) {
    schemaHint.textContent = "No schema selected";
    return;
  }
  schemaHint.textContent = `${selected.sheet_name} sheet · ${selected.columns.join(", ")}`;
}

fileInput.addEventListener("change", () => {
  const file = fileInput.files?.[0];
  fileLabel.textContent = file ? file.name : "No file selected";
});

schemaSelect.addEventListener("change", updateSchemaHint);

chatForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const message = messageInput.value.trim();
  const file = fileInput.files?.[0] || null;
  if (!message && !file) {
    setStatus("Type a message or choose a file.", "error");
    return;
  }

  sendButton.disabled = true;
  setStatus("Checking…");

  if (message) {
    appendBubble("user", message);
  }
  if (file) {
    appendBubble("user", `Uploaded ${file.name}`);
  }

  const formData = new FormData();
  formData.append("message", message);
  formData.append("schema_id", schemaSelect.value);
  formData.append("autofix", autofixToggle.checked ? "true" : "false");
  if (file) {
    formData.append("file", file);
  }

  try {
    const response = await fetch("/api/chat", {
      method: "POST",
      body: formData,
    });
    const payload = await response.json();
    if (!response.ok) {
      throw new Error(payload.detail || "Request failed");
    }

    const assistantMessages = (payload.messages || []).filter(
      (item) => item.role === "assistant"
    );
    for (const item of assistantMessages) {
      appendBubble("assistant", item.content, {
        json_preview: payload.json_preview,
        artifact_id: payload.artifact_id,
      });
    }

    if (payload.validation?.valid) {
      setStatus("Validation passed.", "ok");
    } else if (payload.json_preview?.length) {
      setStatus("Auto-fix produced downloadable output.", "ok");
    } else if (payload.validation) {
      setStatus("Validation found issues.", "error");
    } else {
      setStatus("Ready.");
    }
  } catch (error) {
    appendBubble("assistant", error.message || "Something went wrong.");
    setStatus(error.message || "Request failed", "error");
  } finally {
    sendButton.disabled = false;
    messageInput.value = "";
  }
});

appendBubble(
  "assistant",
  "Drop an .xlsx, .xls, or .csv file here. I validate it against the selected schema, list every problem, auto-fix when I can, and return JSON plus downloads."
);

loadSchemas().catch((error) => {
  setStatus(error.message, "error");
});

