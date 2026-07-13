// Enable Bootstrap tooltips globally
document.addEventListener("DOMContentLoaded", function () {
  var tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
  tooltipTriggerList.forEach(function (el) {
    new bootstrap.Tooltip(el);
  });

  // Simple client-side confirm for approve/reject actions
  document.querySelectorAll("[data-confirm]").forEach(function (el) {
    el.addEventListener("click", function (e) {
      if (!confirm(el.getAttribute("data-confirm"))) {
        e.preventDefault();
      }
    });
  });

  // File input preview (name list)
  const fileInput = document.getElementById("documents");
  if (fileInput) {
    fileInput.addEventListener("change", function () {
      const list = document.getElementById("fileList");
      if (!list) return;
      list.innerHTML = "";
      Array.from(fileInput.files).forEach((f) => {
        const li = document.createElement("li");
        li.textContent = f.name;
        list.appendChild(li);
      });
    });
  }
});
