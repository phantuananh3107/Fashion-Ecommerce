// Validate Order Edit
const formOrderEdit = document.querySelector(".form-order-edit");
if (formOrderEdit) {
  const btnUpdate = formOrderEdit.querySelector(".btn-update");
  console.log(btnUpdate);

  const inputOrderName = formOrderEdit.querySelector(".inner-name");
  const inputOrderPhone = formOrderEdit.querySelector(".inner-phone");

  const messageName = formOrderEdit.querySelector(".message-name");
  const messagePhone = formOrderEdit.querySelector(".message-phone");

  btnUpdate.addEventListener("click", (e) => {
    e.preventDefault();

    let isValid = true;

    const orderNameValue = inputOrderName.value.trim();
    const orderPhoneValue = inputOrderPhone.value.trim();
    if (orderNameValue == "") {
      inputOrderName.style.border = "1px solid var(--ui-error-text)";
      messageName.innerHTML = "Vui lòng nhập tên!";
      isValid = false;
    } else {
      inputOrderName.style.border = "1px solid #D5D5D5";
      messageName.innerHTML = "";
    }

    const regexPhone = /^\d{10}$/;
    if (orderPhoneValue == "") {
      inputOrderPhone.style.border = "1px solid var(--ui-error-text)";
      messagePhone.innerHTML = "Vui lòng nhập số điện thoại!";
      isValid = false;
    } else if (!regexPhone.test(orderPhoneValue)) {
      inputOrderPhone.style.border = "1px solid var(--ui-error-text)";
      messagePhone.innerHTML = "Số điện thoại phải từ 10 chữ số!";
      isValid = false;
    } else {
      inputOrderPhone.style.border = "1px solid #D5D5D5";
      messagePhone.innerHTML = "";
    }

    if (isValid) {
      UI.toast("Cập nhật thành công!", "success");
      window.setTimeout(function () {
        formOrderEdit.submit();
      }, 800);
    }
  });
}

// End Validate Order Edit

const btnUpdateProduct = document.querySelector(".btn-update-product");
if(btnUpdateProduct) {
  btnUpdateProduct.addEventListener("click", () => {
    UI.toast("Cập nhật thành công", "success");
  })
}
