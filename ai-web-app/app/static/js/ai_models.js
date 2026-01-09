document.addEventListener("DOMContentLoaded", () => {
  const modelSearch = document.getElementById("modelSearch");
  const modelList = document.getElementById("modelList");
  const tokenTotal = document.getElementById("tokenTotal");

  const editModalEl = document.getElementById("modelEditModal");
  const editForm = document.getElementById("modelEditForm");
  const editReset = document.getElementById("editReset");
  const editModelId = document.getElementById("editModelId");
  const editName = document.getElementById("editName");
  const editApiUrl = document.getElementById("editApiUrl");
  const editApiKey = document.getElementById("editApiKey");
  const editModelName = document.getElementById("editModelName");
  const editSystemPrompt = document.getElementById("editSystemPrompt");
  const editIsActive = document.getElementById("editIsActive");
  const ensureModalOnBody = (el) => {
    if (!el || el.parentElement === document.body) {
      return;
    }
    document.body.appendChild(el);
  };

  const getModalController = (el) => {
    if (!el) {
      return null;
    }
    if (window.bootstrap && window.bootstrap.Modal) {
      return {
        show: () => {
          ensureModalOnBody(el);
          const instance = bootstrap.Modal.getOrCreateInstance(el, {
            backdrop: true,
            keyboard: true,
          });
          instance.show();
        },
      };
    }
    if (window.jQuery && typeof window.jQuery.fn.modal === "function") {
      return {
        show: () => {
          ensureModalOnBody(el);
          window.jQuery(el).modal({
            backdrop: true,
            keyboard: true,
            show: true,
          });
        },
      };
    }
    return null;
  };

  const editModal = getModalController(editModalEl);

  const testModalEl = document.getElementById("modelTestModal");
  const testModelInfo = document.getElementById("testModelInfo");
  const testModelMeta = document.getElementById("testModelMeta");
  const testChatLog = document.getElementById("testChatLog");
  const testChatInput = document.getElementById("testChatInput");
  const testChatSend = document.getElementById("testChatSend");
  const testChatClear = document.getElementById("testChatClear");
  const testChatStatus = document.getElementById("testChatStatus");
  const testModal = getModalController(testModalEl);

  let testModelId = null;
  let testModelName = "";

  const setStatus = (el, text) => {
    if (el) {
      el.textContent = text;
    }
  };

  const appendMessage = (logEl, role, text) => {
    if (!logEl) {
      return null;
    }
    const msg = document.createElement("div");
    msg.className = `chat-bubble ${role}`;
    msg.textContent = text;
    logEl.appendChild(msg);
    logEl.scrollTop = logEl.scrollHeight;
    return msg;
  };

  const updateTokenUI = (modelId, payload) => {
    if (!payload) {
      return;
    }
    if (tokenTotal && typeof payload.token_total === "number") {
      tokenTotal.textContent = payload.token_total;
    }
    if (typeof payload.model_total === "number") {
      const tokenEl = document.querySelector(
        `.model-token[data-model-id="${modelId}"]`
      );
      if (tokenEl) {
        tokenEl.textContent = payload.model_total;
      }
    }
  };

  const createChatSession = ({
    logEl,
    inputEl,
    sendBtn,
    statusEl,
    getModelId,
    getModelName,
  }) => {
    let history = [];

    const reset = (statusText) => {
      if (logEl) {
        logEl.innerHTML = "";
      }
      history = [];
      if (statusText !== undefined) {
        setStatus(statusEl, statusText);
      }
    };

    const send = async () => {
      const text = inputEl ? inputEl.value.trim() : "";
      const modelId = getModelId ? getModelId() : null;
      const modelName = getModelName ? getModelName() : "";
      if (!modelId) {
        setStatus(statusEl, "请先选择模型后再测试。");
        return;
      }
      if (!text) {
        return;
      }
      appendMessage(logEl, "user", text);
      history.push({ role: "user", content: text });
      if (inputEl) {
        inputEl.value = "";
      }
      setStatus(
        statusEl,
        modelName ? `正在连接模型：${modelName}...` : "正在连接模型..."
      );
      const placeholder = appendMessage(logEl, "assistant", "正在生成回复...");
      const historyPayload = history.slice(-12);
      try {
        const resp = await fetch("/ai-models/test", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            model_id: modelId,
            message: text,
            messages: historyPayload,
          }),
        });
        const data = await resp.json().catch(() => ({}));
        if (!resp.ok) {
          const errorText = data.error || `连接失败 (${resp.status})`;
          if (placeholder) {
            placeholder.textContent = errorText;
          }
          setStatus(statusEl, errorText);
          return;
        }
        const reply = data.reply || "无响应";
        if (placeholder) {
          placeholder.textContent = reply;
        }
        history.push({ role: "assistant", content: reply });
        setStatus(statusEl, "连接成功。");
        updateTokenUI(modelId, data);
      } catch (err) {
        if (placeholder) {
          placeholder.textContent = "连接失败";
        }
        setStatus(statusEl, "连接失败，请检查模型配置与网络。");
      }
    };

    if (sendBtn) {
      sendBtn.addEventListener("click", send);
    }

    if (inputEl) {
      inputEl.addEventListener("keydown", (event) => {
        if (event.key === "Enter" && !event.shiftKey) {
          event.preventDefault();
          send();
        }
      });
    }

    return {
      reset,
      setStatus: (text) => setStatus(statusEl, text),
    };
  };

  const testChat = createChatSession({
    logEl: testChatLog,
    inputEl: testChatInput,
    sendBtn: testChatSend,
    statusEl: testChatStatus,
    getModelId: () => testModelId,
    getModelName: () => testModelName,
  });

  if (modelSearch && modelList) {
    modelSearch.addEventListener("input", (event) => {
      const keyword = event.target.value.trim().toLowerCase();
      modelList.querySelectorAll(".ai-model-card").forEach((item) => {
        const name = item.dataset.name || "";
        const model = item.dataset.model || "";
        const matched = !keyword || name.includes(keyword) || model.includes(keyword);
        item.style.display = matched ? "" : "none";
      });
    });
  }

  const showTestModal = (btn) => {
    testModelId = Number(btn.dataset.id || 0) || null;
    testModelName = btn.dataset.name || btn.dataset.modelName || "";
    const modelName = btn.dataset.modelName || "";
    const apiUrl = btn.dataset.apiUrl || "";
    const isActive = btn.dataset.active !== "0";
    if (testModelInfo) {
      testModelInfo.textContent = `${testModelName} | ${modelName}`;
    }
    if (testModelMeta) {
      testModelMeta.textContent = apiUrl ? `API: ${apiUrl}` : "API 信息未配置";
    }
    if (testChatInput) {
      testChatInput.disabled = !isActive;
    }
    if (testChatSend) {
      testChatSend.disabled = !isActive;
    }
    testChat.reset(
      isActive ? `当前模型：${testModelName}` : "该模型已停用，无法测试。"
    );
    if (testModal) {
      testModal.show();
    }
    if (isActive && testChatInput) {
      testChatInput.focus();
    }
  };

  const showEditModal = (btn) => {
    if (!editForm) {
      return;
    }
    editModelId.value = btn.dataset.id || "";
    editName.value = btn.dataset.name || "";
    editApiUrl.value = btn.dataset.apiUrl || "";
    editModelName.value = btn.dataset.modelName || "";
    editSystemPrompt.value = btn.dataset.systemPrompt || "";
    editIsActive.checked = btn.dataset.active === "1";
    editApiKey.value = "";
    if (editModal) {
      editModal.show();
    }
  };

  if (modelList) {
    modelList.addEventListener("click", (event) => {
      const target = event.target instanceof Element ? event.target : null;
      const btn = target?.closest("button[data-action]");
      if (!btn) {
        return;
      }
      event.preventDefault();
      const action = btn.dataset.action;
      if (action === "test") {
        showTestModal(btn);
      } else if (action === "edit") {
        showEditModal(btn);
      }
    });
  }

  if (testChatClear) {
    testChatClear.addEventListener("click", () => {
      testChat.reset("新对话已开始。");
    });
  }

  if (editReset) {
    editReset.addEventListener("click", () => {
      editModelId.value = "";
      editName.value = "";
      editApiUrl.value = "";
      editModelName.value = "";
      editSystemPrompt.value = "";
      editIsActive.checked = false;
      editApiKey.value = "";
    });
  }

  document.querySelectorAll("form[data-confirm='delete']").forEach((form) => {
    form.addEventListener("submit", (event) => {
      if (!confirm("确认删除该模型及其token统计数据吗？")) {
        event.preventDefault();
      }
    });
  });
});
