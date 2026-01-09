document.addEventListener("DOMContentLoaded", () => {
  const selectAll = document.getElementById("dataSelectAll");
  const deleteForm = document.getElementById("dataDeleteForm");
  const batchDeleteBtn = document.getElementById("batchDeleteBtn");
  const batchDeepBtn = document.getElementById("batchDeepBtn");
  const modalEl = document.getElementById("deepProgressModal");
  const progressBar = document.getElementById("deepProgressBar");
  const progressStatus = document.getElementById("deepProgressStatus");
  const progressLog = document.getElementById("deepProgressLog");

  const getChecked = () => document.querySelectorAll(".data-checkbox:checked");

  const getModalController = (el) => {
    if (!el) {
      return null;
    }
    if (window.bootstrap && window.bootstrap.Modal) {
      return {
        show: () => {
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
        show: () =>
          window.jQuery(el).modal({ backdrop: true, keyboard: true, show: true }),
      };
    }
    return null;
  };

  const modal = getModalController(modalEl);
  let deepStream = null;

  if (selectAll) {
    selectAll.addEventListener("change", (event) => {
      document.querySelectorAll(".data-checkbox").forEach((input) => {
        input.checked = event.target.checked;
      });
    });
  }

  const resetProgress = () => {
    if (progressLog) {
      progressLog.innerHTML = "";
    }
    if (progressBar) {
      progressBar.style.width = "0%";
    }
    if (progressStatus) {
      progressStatus.textContent = "准备开始...";
    }
  };

  const appendProgress = (text, status) => {
    if (!progressLog) {
      return;
    }
    const msg = document.createElement("div");
    const level = status === "success" ? "success" : "failed";
    msg.className = `deep-progress-item ${level}`;
    msg.textContent = text;
    progressLog.appendChild(msg);
    progressLog.scrollTop = progressLog.scrollHeight;
  };

  const closeStream = () => {
    if (deepStream) {
      deepStream.close();
      deepStream = null;
    }
  };

  const startDeepCollect = (ids) => {
    if (!ids.length) {
      alert("请先选择数据。");
      return;
    }
    resetProgress();
    if (modal) {
      modal.show();
    }
    closeStream();
    const url = `/data/deep/stream?ids=${ids.join(",")}`;
    deepStream = new EventSource(url);
    deepStream.onmessage = (evt) => {
      const payload = JSON.parse(evt.data || "{}");
      if (payload.type === "start") {
        if (progressStatus) {
          progressStatus.textContent = `开始采集，共 ${payload.total || 0} 条`;
        }
      } else if (payload.type === "progress") {
        const total = payload.total || 1;
        const index = payload.index || 0;
        const percent = Math.min(100, Math.round((index / total) * 100));
        if (progressBar) {
          progressBar.style.width = `${percent}%`;
        }
        const statusText =
          payload.status === "success"
            ? "采集成功"
            : `采集失败${payload.message ? `：${payload.message}` : ""}`;
        appendProgress(`ID ${payload.item_id} - ${statusText}`, payload.status);
        if (progressStatus) {
          progressStatus.textContent = `已完成 ${index} / ${total}`;
        }
      } else if (payload.type === "done") {
        if (progressStatus) {
          progressStatus.textContent = `完成：成功 ${payload.success || 0} 条，失败 ${
            payload.failed || 0
          } 条`;
        }
        closeStream();
      }
    };
    deepStream.onerror = () => {
      appendProgress("采集连接异常，请重试。", "failed");
      closeStream();
    };
  };

  if (batchDeleteBtn) {
    batchDeleteBtn.addEventListener("click", () => {
      const checked = getChecked();
      if (!checked.length) {
        alert("请先选择数据。");
        return;
      }
      deleteForm.action = "/data/delete";
      deleteForm.submit();
    });
  }

  if (batchDeepBtn) {
    batchDeepBtn.addEventListener("click", () => {
      const checked = getChecked();
      const ids = Array.from(checked).map((input) => input.value);
      startDeepCollect(ids);
    });
  }

  document.querySelectorAll(".data-deep-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const id = btn.dataset.id;
      startDeepCollect(id ? [id] : []);
    });
  });
});
