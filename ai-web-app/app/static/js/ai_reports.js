document.addEventListener("DOMContentLoaded", () => {
  const sidebar = document.getElementById("sidebar");
  const sidebarToggle = document.getElementById("sidebarToggle");
  const sessionList = document.getElementById("sessionList");
  const sessionTitle = document.getElementById("sessionTitle");
  const sessionMeta = document.getElementById("sessionMeta");
  const newChatBtn = document.getElementById("newChatBtn");
  const saveSessionBtn = document.getElementById("saveSessionBtn");
  const deleteSessionBtn = document.getElementById("deleteSessionBtn");
  const chatWindow = document.getElementById("chatWindow");
  const chatInput = document.getElementById("chatInput");
  const chatSend = document.getElementById("chatSend");
  const chatStatus = document.getElementById("chatStatus");
  const clearChatBtn = document.getElementById("clearChatBtn");

  let activeSessionId = null;
  let sessions = [];

  if (sidebarToggle) {
    sidebarToggle.addEventListener("click", () => {
      sidebar.classList.toggle("open");
    });
  }

  const setStatus = (text) => {
    if (chatStatus) {
      chatStatus.textContent = text;
    }
  };

  const renderMessage = (role, content) => {
    if (!chatWindow) {
      return;
    }
    const bubble = document.createElement("div");
    bubble.className = `chat-bubble ${role}`;
    bubble.textContent = content;
    chatWindow.appendChild(bubble);
    chatWindow.scrollTop = chatWindow.scrollHeight;
  };

  const clearMessages = () => {
    if (chatWindow) {
      chatWindow.innerHTML = "";
    }
  };

  const refreshSessionMeta = (session) => {
    if (!sessionTitle || !sessionMeta) {
      return;
    }
    sessionTitle.textContent = session?.title || "新对话";
    sessionMeta.textContent = session?.is_saved ? "已保存" : "未保存";
  };

  const renderSessionList = () => {
    if (!sessionList) {
      return;
    }
    sessionList.innerHTML = "";
    sessions.forEach((session) => {
      const item = document.createElement("button");
      item.type = "button";
      item.className = "btn btn-outline-light btn-sm w-100 text-start";
      if (session.id === activeSessionId) {
        item.classList.add("active");
      }
      item.textContent = session.title;
      item.addEventListener("click", () => {
        loadSession(session.id);
      });
      sessionList.appendChild(item);
    });
  };

  const fetchSessions = async () => {
    const resp = await fetch("/ai-reports/sessions");
    const data = await resp.json();
    if (!resp.ok) {
      throw new Error(data.error || "加载失败");
    }
    sessions = data;
  };

  const createSession = async () => {
    const resp = await fetch("/ai-reports/sessions/create", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title: "新对话" }),
    });
    const data = await resp.json();
    if (!resp.ok) {
      throw new Error(data.error || "创建失败");
    }
    return data;
  };

  const loadSession = async (sessionId) => {
    const resp = await fetch(`/ai-reports/sessions/${sessionId}`);
    const data = await resp.json();
    if (!resp.ok) {
      setStatus(data.error || "加载失败");
      return;
    }
    activeSessionId = sessionId;
    clearMessages();
    data.messages.forEach((msg) => renderMessage(msg.role, msg.content));
    refreshSessionMeta(data.session);
    renderSessionList();
  };

  const init = async () => {
    try {
      await fetchSessions();
      if (!sessions.length) {
        const created = await createSession();
        sessions = [{ id: created.id, title: created.title, is_saved: 0 }];
      }
      activeSessionId = sessions[0].id;
      renderSessionList();
      await loadSession(activeSessionId);
    } catch (err) {
      setStatus("会话加载失败");
    }
  };

  const sendMessage = async () => {
    const text = chatInput.value.trim();
    if (!text || !activeSessionId) {
      return;
    }
    renderMessage("user", text);
    chatInput.value = "";
    setStatus("正在生成回复...");
    try {
      const resp = await fetch("/ai-reports/send", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: activeSessionId, message: text }),
      });
      const data = await resp.json();
      if (!resp.ok) {
        renderMessage("assistant", data.error || "连接失败");
        setStatus("连接失败");
        return;
      }
      renderMessage("assistant", data.reply || "无响应");
      setStatus("完成");
      await fetchSessions();
      renderSessionList();
    } catch (err) {
      renderMessage("assistant", "连接失败");
      setStatus("连接失败");
    }
  };

  if (chatSend) {
    chatSend.addEventListener("click", sendMessage);
  }

  if (chatInput) {
    chatInput.addEventListener("keydown", (event) => {
      if (event.key === "Enter" && !event.shiftKey) {
        event.preventDefault();
        sendMessage();
      }
    });
  }

  if (newChatBtn) {
    newChatBtn.addEventListener("click", async () => {
      try {
        const created = await createSession();
        await fetchSessions();
        activeSessionId = created.id;
        renderSessionList();
        clearMessages();
        refreshSessionMeta({ title: created.title, is_saved: 0 });
      } catch (err) {
        setStatus("新会话创建失败");
      }
    });
  }

  if (saveSessionBtn) {
    saveSessionBtn.addEventListener("click", async () => {
      if (!activeSessionId) {
        return;
      }
      const resp = await fetch(`/ai-reports/sessions/${activeSessionId}/save`, {
        method: "POST",
      });
      const data = await resp.json();
      if (!resp.ok) {
        setStatus(data.error || "保存失败");
        return;
      }
      await fetchSessions();
      renderSessionList();
      const session = sessions.find((item) => item.id === activeSessionId);
      refreshSessionMeta(session);
      setStatus("已保存");
    });
  }

  if (deleteSessionBtn) {
    deleteSessionBtn.addEventListener("click", async () => {
      if (!activeSessionId) {
        return;
      }
      const ok = confirm("确认删除该会话吗？");
      if (!ok) {
        return;
      }
      const resp = await fetch(`/ai-reports/sessions/${activeSessionId}/delete`, {
        method: "POST",
      });
      if (resp.ok) {
        await fetchSessions();
        activeSessionId = sessions.length ? sessions[0].id : null;
        renderSessionList();
        if (activeSessionId) {
          await loadSession(activeSessionId);
        } else {
          clearMessages();
          refreshSessionMeta(null);
        }
      }
    });
  }

  if (clearChatBtn) {
    clearChatBtn.addEventListener("click", () => {
      clearMessages();
    });
  }

  init();
});
