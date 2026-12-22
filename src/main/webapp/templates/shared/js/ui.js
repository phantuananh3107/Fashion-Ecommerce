(function () {
  "use strict";

  const dialogQueue = [];
  let dialogIsOpen = false;
  let toastRegion;

  function openNextDialog() {
    if (dialogIsOpen || dialogQueue.length === 0) return;
    dialogIsOpen = true;

    const request = dialogQueue.shift();
    const previousFocus = document.activeElement;
    const overlay = document.createElement("div");
    const dialog = document.createElement("section");
    const title = document.createElement("h2");
    const message = document.createElement("p");
    const input = request.type === "prompt" ? document.createElement("input") : null;
    const actions = document.createElement("div");
    const cancelButton = document.createElement("button");
    const confirmButton = document.createElement("button");
    let closing = false;

    overlay.className = "ui-modal-overlay";
    dialog.className = "ui-dialog";
    dialog.setAttribute("role", "dialog");
    dialog.setAttribute("aria-modal", "true");
    dialog.setAttribute("aria-labelledby", "ui-dialog-title");
    dialog.setAttribute("aria-describedby", "ui-dialog-message");
    title.className = "ui-dialog-title";
    title.id = "ui-dialog-title";
    title.textContent = request.options.title || (request.type === "confirm" ? "Xác nhận" : request.type === "prompt" ? "Nhập thông tin" : "Thông báo");
    message.className = "ui-dialog-message";
    message.id = "ui-dialog-message";
    message.textContent = String(request.message);
    actions.className = "ui-dialog-actions";
    cancelButton.type = "button";
    cancelButton.className = "ui-dialog-button is-secondary";
    cancelButton.textContent = request.options.cancelText || "Hủy";
    confirmButton.type = "button";
    confirmButton.className = "ui-dialog-button";
    confirmButton.textContent = request.options.confirmText || (request.options.danger ? "Xóa" : request.type === "alert" || request.type === "prompt" ? "Đồng ý" : "Xác nhận");
    if (request.options.danger) confirmButton.classList.add("is-danger");
    if (input) {
      input.className = "ui-dialog-input";
      input.type = request.options.inputType || "text";
      input.value = request.options.defaultValue || "";
      input.setAttribute("aria-label", String(request.message));
    }

    function finish(result) {
      if (closing) return;
      closing = true;
      overlay.classList.remove("is-open");
      window.setTimeout(function () {
        overlay.remove();
        if (previousFocus instanceof HTMLElement && previousFocus.isConnected) previousFocus.focus();
        request.resolve(result);
        dialogIsOpen = false;
        openNextDialog();
      }, 190);
    }

    confirmButton.addEventListener("click", function () {
      finish(input ? input.value : true);
    });
    cancelButton.addEventListener("click", function () {
      finish(input ? null : false);
    });
    overlay.addEventListener("click", function (event) {
      if (event.target === overlay) finish(input ? null : false);
    });
    overlay.addEventListener("keydown", function (event) {
      if (event.key === "Escape") {
        event.preventDefault();
        finish(input ? null : false);
      } else if (event.key === "Enter" && event.target !== confirmButton && event.target !== cancelButton) {
        event.preventDefault();
        finish(input ? input.value : true);
      } else if (event.key === "Tab") {
        event.preventDefault();
        const focusableElements = Array.from(dialog.querySelectorAll("input:not(:disabled), button:not(:disabled)"));
        const currentIndex = focusableElements.indexOf(document.activeElement);
        const direction = event.shiftKey ? -1 : 1;
        if (focusableElements.length) {
          const nextIndex = (currentIndex + direction + focusableElements.length) % focusableElements.length;
          focusableElements[nextIndex].focus();
        }
      }
    });

    actions.appendChild(cancelButton);
    if (request.type === "confirm" || request.type === "prompt") actions.appendChild(confirmButton);
    else cancelButton.textContent = "Đồng ý";
    dialog.append(title, message);
    if (input) dialog.appendChild(input);
    dialog.appendChild(actions);
    overlay.appendChild(dialog);
    document.body.appendChild(overlay);
    window.requestAnimationFrame(function () {
      overlay.classList.add("is-open");
      (input || (request.type === "confirm" ? confirmButton : cancelButton)).focus();
    });
  }

  function showDialog(type, message, options) {
    return new Promise(function (resolve) {
      dialogQueue.push({ type: type, message: message, options: options || {}, resolve: resolve });
      openNextDialog();
    });
  }

  function getToastRegion() {
    if (!toastRegion || !toastRegion.isConnected) {
      toastRegion = document.createElement("div");
      toastRegion.className = "ui-toast-region";
      toastRegion.setAttribute("aria-live", "polite");
      toastRegion.setAttribute("aria-relevant", "additions");
      document.body.appendChild(toastRegion);
    }
    return toastRegion;
  }

  const UI = {
    confirm: function (message, options) {
      return showDialog("confirm", message, options);
    },
    alert: function (message, options) {
      return showDialog("alert", message, options).then(function () {});
    },
    prompt: function (message, options) {
      return showDialog("prompt", message, options);
    },
    toast: function (message, typeOrOptions) {
      const options = typeof typeOrOptions === "string" ? { type: typeOrOptions } : typeOrOptions || {};
      const toast = document.createElement("div");
      const toastType = ["success", "error", "warning", "info"].includes(options.type) ? options.type : "info";
      const icon = document.createElement("span");
      const content = document.createElement("span");
      const closeButton = document.createElement("button");
      const defaultDuration = 2800;
      const duration = Number.isFinite(options.duration) && options.duration >= 0 ? options.duration : defaultDuration;

      toast.className = "ui-toast is-" + toastType;
      toast.setAttribute("role", toastType === "error" || toastType === "warning" ? "alert" : "status");
      icon.className = "ui-toast-icon";
      icon.setAttribute("aria-hidden", "true");
      icon.textContent = toastType === "success" ? "✓" : toastType === "error" ? "×" : toastType === "warning" ? "!" : "i";
      content.textContent = String(message);
      closeButton.type = "button";
      closeButton.className = "ui-toast-close";
      closeButton.setAttribute("aria-label", "Đóng thông báo");
      closeButton.textContent = "×";
      closeButton.addEventListener("click", function () {
        toast.classList.remove("is-visible");
        window.setTimeout(function () { toast.remove(); }, 170);
      });
      toast.append(icon, content, closeButton);
      getToastRegion().appendChild(toast);
      window.requestAnimationFrame(function () {
        toast.classList.add("is-visible");
      });
      window.setTimeout(function () {
        toast.classList.remove("is-visible");
        window.setTimeout(function () {
          toast.remove();
        }, 170);
      }, duration);
    }
  };

  window.UI = UI;

  const pendingConfirmations = new WeakSet();
  const approvedClicks = new WeakSet();
  const approvedSubmits = new WeakSet();

  document.addEventListener("click", function (event) {
    const origin = event.target;
    const element = origin instanceof Element ? origin.closest("a[data-confirm], button[data-confirm]") : null;
    if (!element) return;
    if (approvedClicks.has(element)) {
      approvedClicks.delete(element);
      return;
    }
    event.preventDefault();
    event.stopImmediatePropagation();
    if (pendingConfirmations.has(element)) return;

    pendingConfirmations.add(element);
    UI.confirm(element.dataset.confirm, {
      danger: element.hasAttribute("data-confirm-danger"),
      confirmText: element.dataset.confirmText
    }).then(function (confirmed) {
      if (!confirmed || !element.isConnected) return;
      const form = element.closest("form");
      if (form && element instanceof HTMLButtonElement && (element.type === "submit" || element.type === "image")) {
        approvedSubmits.add(form);
      }
      approvedClicks.add(element);
      element.click();
    }).finally(function () {
      pendingConfirmations.delete(element);
    });
  }, true);

  document.addEventListener("submit", function (event) {
    const form = event.target;
    if (!(form instanceof HTMLFormElement) || !form.hasAttribute("data-confirm")) return;
    if (approvedSubmits.has(form)) {
      approvedSubmits.delete(form);
      return;
    }
    event.preventDefault();
    event.stopImmediatePropagation();
    if (pendingConfirmations.has(form)) return;

    pendingConfirmations.add(form);
    UI.confirm(form.dataset.confirm, {
      danger: form.hasAttribute("data-confirm-danger"),
      confirmText: form.dataset.confirmText
    }).then(function (confirmed) {
      if (!confirmed || !form.isConnected) return;
      approvedSubmits.add(form);
      if (typeof form.requestSubmit === "function") {
        if (event.submitter instanceof HTMLElement && event.submitter.form === form) form.requestSubmit(event.submitter);
        else form.requestSubmit();
      } else {
        const submitButton = document.createElement("button");
        submitButton.type = "submit";
        submitButton.hidden = true;
        form.appendChild(submitButton);
        submitButton.click();
        submitButton.remove();
      }
    }).finally(function () {
      pendingConfirmations.delete(form);
    });
  }, true);
})();
