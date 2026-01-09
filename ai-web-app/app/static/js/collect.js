document.addEventListener("DOMContentLoaded", () => {
  const form = document.getElementById("collectForm");
  const queryInput = document.getElementById("collectQuery");
  const limitInput = document.getElementById("collectLimit");
  const statusEl = document.getElementById("collectStatus");
  const listEl = document.getElementById("collectResultList");
  const saveBtn = document.getElementById("collectSave");
  const clearBtn = document.getElementById("collectClear");
  const stopBtn = document.getElementById("collectStop");
  const selectAll = document.getElementById("collectSelectAll");
  const countEl = document.getElementById("collectCount");
  const defaultCover = "/static/img/default-cover.svg";

  let eventSource = null;
  let itemIndex = 0;
  const itemStore = new Map();

  const updateCount = () => {
    countEl.textContent = `已加载 ${itemStore.size} 条`;
  };

  const getSelectedSources = () => {
    const inputs = document.querySelectorAll(".switch-input:checked");
    return Array.from(inputs).map((input) => input.value);
  };

  const closeStream = () => {
    if (eventSource) {
      eventSource.close();
      eventSource = null;
    }
  };

  const clearList = () => {
    listEl.innerHTML = "";
    itemIndex = 0;
    itemStore.clear();
    updateCount();
  };

  const appendItem = (item) => {
    itemIndex += 1;
    const itemId = `collect-item-${itemIndex}`;
    itemStore.set(itemId, item);

    const card = document.createElement("div");
    card.className = "collect-card";
    const checkLabel = document.createElement("label");
    checkLabel.className = "collect-check";
    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.className = "collect-checkbox";
    checkbox.value = itemId;
    const checkMark = document.createElement("span");
    checkLabel.appendChild(checkbox);
    checkLabel.appendChild(checkMark);

    const cover = document.createElement("div");
    cover.className = "collect-cover";
    const img = document.createElement("img");
    img.src = item.image_url || defaultCover;
    img.alt = "cover";
    cover.appendChild(img);

    const content = document.createElement("div");
    content.className = "collect-content";
    const title = document.createElement("a");
    title.className = "collect-title";
    title.href = item.url || "#";
    title.target = "_blank";
    title.rel = "noopener";
    title.textContent = item.title || "未命名内容";
    const summary = document.createElement("div");
    summary.className = "collect-summary";
    summary.textContent = item.summary || "暂无摘要";
    const meta = document.createElement("div");
    meta.className = "collect-meta";
    const sourceSpan = document.createElement("span");
    sourceSpan.textContent = `来源：${item.source_name || item.source_code || "-"}`;
    const timeSpan = document.createElement("span");
    timeSpan.textContent = `时间：${item.timestamp || "-"}`;
    meta.appendChild(sourceSpan);
    meta.appendChild(timeSpan);
    content.appendChild(title);
    content.appendChild(summary);
    content.appendChild(meta);

    card.appendChild(checkLabel);
    card.appendChild(cover);
    card.appendChild(content);
    listEl.appendChild(card);
    if (selectAll && selectAll.checked) {
      checkbox.checked = true;
    }
    listEl.scrollTop = listEl.scrollHeight;
    updateCount();
  };

  if (form) {
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      const query = queryInput.value.trim();
      const limit = limitInput.value.trim() || "10";
      const sources = getSelectedSources();
      if (!query) {
        statusEl.textContent = "请输入关键字。";
        return;
      }
      if (!sources.length) {
        statusEl.textContent = "请选择至少一个爬虫源。";
        return;
      }
      clearList();
      statusEl.textContent = "采集中，请稍候...";
      closeStream();
      const url = `/collect/stream?query=${encodeURIComponent(query)}&sources=${sources.join(
        ","
      )}&limit=${encodeURIComponent(limit)}`;
      eventSource = new EventSource(url);
      eventSource.onmessage = (evt) => {
        const payload = JSON.parse(evt.data || "{}");
        if (payload.type === "item") {
          appendItem(payload.item || {});
        } else if (payload.type === "error") {
          statusEl.textContent = `${payload.source || "爬虫"}：${payload.message || "采集失败"}`;
        } else if (payload.type === "done") {
          statusEl.textContent = "采集完成，可勾选保存。";
          closeStream();
        }
      };
      eventSource.onerror = () => {
        statusEl.textContent = "采集连接异常，请重试。";
        closeStream();
      };
    });
  }

  if (stopBtn) {
    stopBtn.addEventListener("click", () => {
      statusEl.textContent = "采集已停止。";
      closeStream();
    });
  }

  if (clearBtn) {
    clearBtn.addEventListener("click", () => {
      clearList();
      statusEl.textContent = "已清空列表。";
    });
  }

  if (saveBtn) {
    saveBtn.addEventListener("click", async () => {
      const checked = document.querySelectorAll(".collect-checkbox:checked");
      if (!checked.length) {
        statusEl.textContent = "请选择要保存的数据。";
        return;
      }
      const items = Array.from(checked)
        .map((input) => itemStore.get(input.value))
        .filter(Boolean);
      try {
        const resp = await fetch("/collect/save", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ items }),
        });
        const data = await resp.json();
        const saved = data.saved || 0;
        const dup = data.duplicates || 0;
        statusEl.textContent = `新增 ${saved} 条，重复 ${dup} 条。`;
      } catch (err) {
        statusEl.textContent = "保存失败，请重试。";
      }
    });
  }

  if (selectAll) {
    selectAll.addEventListener("change", (event) => {
      const checked = event.target.checked;
      document.querySelectorAll(".collect-checkbox").forEach((input) => {
        input.checked = checked;
      });
    });
  }
});
