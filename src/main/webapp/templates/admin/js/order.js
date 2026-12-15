const tableSection6 = document.querySelector(".section-6");

if (tableSection6) {
    const parent = tableSection6.querySelector("tbody");

    tableSection6.addEventListener("click", async (event) => {
        const removeBtn = event.target.closest(".inner-remove");

        if (removeBtn) {
            const orderId = removeBtn.dataset.orderId;

            const confirmed = await UI["confirm"]("Bạn có chắc chắn muốn xóa đơn hàng này?", { danger: true });
            if (!confirmed) return;

            try {
                const response = await fetch(`/admin-delete-order`, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/x-www-form-urlencoded',
                    },
                    body: `orderId=${orderId}`
                });

                if (response.ok) {
                    // Xoá khỏi giao diện
                    const row = removeBtn.closest("tr");
                    parent.removeChild(row);
                    UI.toast("Đã xóa đơn hàng thành công.", "success");
                } else {
                    UI.toast("Xóa đơn hàng thất bại!", "error");
                }
            } catch (error) {
                console.error("Lỗi khi gửi yêu cầu:", error);
                UI.toast("Lỗi khi gửi yêu cầu đến server.", "error");
            }
        }
    });
}
