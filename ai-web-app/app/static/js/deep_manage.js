document.addEventListener("DOMContentLoaded", () => {
  const selectAll = document.getElementById("deepSelectAll");
  const deleteForm = document.getElementById("deepDeleteForm");
  const batchDeleteBtn = document.getElementById("deepBatchDeleteBtn");
  const modalEl = document.getElementById("deepEditModal");
  const editForm = document.getElementById("deepEditForm");

  const editId = document.getElementById("deepEditId");
  const editTitle = document.getElementById("deepEditTitle");
  const editUrl = document.getElementById("deepEditUrl");
  const editStatus = document.getElementById("deepEditStatus");
  const editMessage = document.getElementById("deepEditMessage");
  const editRaw = document.getElementById("deepEditRaw");
  const editAi = document.getElementById("deepEditAi");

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

  const getChecked = () => document.querySelectorAll(".deep-checkbox:checked");

  if (selectAll) {
    selectAll.addEventListener("change", (event) => {
      document.querySelectorAll(".deep-checkbox").forEach((input) => {
        input.checked = event.target.checked;
      });
    });
  }

  if (batchDeleteBtn) {
    batchDeleteBtn.addEventListener("click", () => {
      const checked = getChecked();
      if (!checked.length) {
        alert("请先选择数据。");
        return;
      }
      deleteForm.submit();
    });
  }

  document.querySelectorAll(".deep-edit-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      if (!editForm) {
        return;
      }
      const id = btn.dataset.id || "";
      editId.value = id;
      editTitle.value = btn.dataset.title || "";
      editUrl.value = btn.dataset.url || "";
      editStatus.value = btn.dataset.status || "";
      editMessage.value = btn.dataset.message || "";
      editRaw.value = "";
      editAi.value = "";
      if (modal) {
        modal.show();
      }
      if (!id) {
        return;
      }
      try {
        const resp = await fetch(`/deep-collects/detail/${id}`);
        const data = await resp.json();
        if (!resp.ok) {
          return;
        }
        editTitle.value = data.title || "";
        editUrl.value = data.url || "";
        editStatus.value = data.status || "";
        editMessage.value = data.message || "";
        editRaw.value = data.raw_content || "";
        editAi.value = data.ai_content || "";
      } catch (err) {
        // keep modal open with existing data
      }
    });
  });
});
