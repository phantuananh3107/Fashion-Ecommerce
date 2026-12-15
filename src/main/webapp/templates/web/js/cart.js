/**
 * TA shop - Cart Logic (SSR Version)
 * Fix: Validate ngay khi người dùng gõ số, bắt sự kiện phím Enter và gửi API chuẩn xác.
 */

const contextPath = window.location.pathname.includes('/jsp_servlet_war_exploded') ? '/jsp_servlet_war_exploded' : '';

function setCartDrawerOpen(isOpen) {
    $('#miniCartSidebar, #miniCartOverlay').toggleClass('active', isOpen);
    document.body.classList.toggle('cart-drawer-open', isOpen);
}

$(document).ready(function() {
    if (sessionStorage.getItem('keepMiniCartOpen') === 'true') {
        $('#miniCartSidebar').css('transition', 'none');
        setCartDrawerOpen(true);
        setTimeout(function() {
            $('#miniCartSidebar').css('transition', 'transform 0.3s ease-in-out');
        }, 50);
        sessionStorage.removeItem('keepMiniCartOpen');
    }

    $(document).on('click', '.header .inner-cart a, .cart-icon, .bag-icon, #openMiniCart', function(e) {
        e.preventDefault();
        e.stopPropagation();

        if (window.location.pathname.includes('/customer/cart') || window.location.pathname.includes('/customer/checkout')) {
            window.location.href = contextPath + '/customer/cart';
            return;
        }
        setCartDrawerOpen(true);
    });

    $(document).on('click', '#miniCartClose, #miniCartOverlay', function() {
        setCartDrawerOpen(false);
    });

    // ==========================================
    // TĂNG SỐ LƯỢNG (+)
    // ==========================================
    $(document).on('click', '.btn-qty-up', function() {
        const pid = $(this).attr('data-product-id');
        const size = $(this).attr('data-product-size');
        const $input = $(this).closest('.item-quantity-control').find('.qty-input-manual');
        const currentQty = parseInt($input.val()) || 1;
        const maxQty = parseInt($(this).attr('data-product-max')) || 0;

        if (currentQty < maxQty) {
            updateCartQuantity(pid, size, 'up');
        } else {
            showToast("Kho chỉ còn tối đa " + maxQty + " sản phẩm!", "warning");
        }
    });

    // ==========================================
    // GIẢM SỐ LƯỢNG (-)
    // ==========================================
    $(document).on('click', '.btn-qty-down', function() {
        const pid = $(this).attr('data-product-id');
        const size = $(this).attr('data-product-size');
        const $input = $(this).closest('.item-quantity-control').find('.qty-input-manual');
        const currentQty = parseInt($input.val()) || 1;

        if (currentQty <= 1) {
            showToast('! Đã xóa sản phẩm khỏi giỏ hàng', "success");
        }
        updateCartQuantity(pid, size, 'down');
    });

    // ==========================================
    // BẮT SỰ KIỆN GÕ PHÍM TRỰC TIẾP (GIÁM SÁT REALTIME)
    // ==========================================
    $(document).on('input', '.qty-input-manual', function() {
        let val = parseInt($(this).val());
        const maxQty = parseInt($(this).attr('data-product-max')) || 0;

        if (!isNaN(val)) {
            if (val > maxQty) {
                showToast("Kho chỉ còn tối đa " + maxQty + " sản phẩm!", "warning");
                $(this).val(maxQty); // Ép lùi về số max của kho ngay lập tức
            }
        }
    });

    // THÊM MỚI: Bắt sự kiện ấn phím ENTER (Mã 13) để tương thích trên Chrome
    $(document).on('keypress', '.qty-input-manual', function(e) {
        if (e.which === 13) {
            e.preventDefault();
            $(this).blur(); // Ép trình duyệt kích hoạt sự kiện 'change' bên dưới
        }
    });

    // Khi gõ xong (Enter hoặc Click chuột ra ngoài) -> Gửi AJAX lưu xuống Backend
    $(document).on('change', '.qty-input-manual', function() {
        const pid = $(this).attr('data-product-id');
        const size = $(this).attr('data-product-size');
        let val = parseInt($(this).val());
        const maxQty = parseInt($(this).attr('data-product-max')) || 0;

        if (isNaN(val) || val < 1) {
            val = 1;
            $(this).val(val);
        }

        // Gọi Backend thông qua hàm dùng chung đã được sửa
        updateCartQuantity(pid, size, 'set', val);
    });

    // XÓA ITEM
    $(document).on('click', '.btn-remove-item', function(e) {
        e.preventDefault();
        const button = this;
        UI["confirm"]("Bạn có chắc chắn muốn xóa sản phẩm này khỏi giỏ hàng?", { danger: true }).then(function(confirmed) {
            if (!confirmed) return;
            const pid = $(button).attr('data-product-id');
            const size = $(button).attr('data-product-size');
            deleteCartItem(pid, size);
        });
    });
});

// ========== AJAX FUNCTIONS ==========

// SỬA QUAN TRỌNG: Thêm tham số qty=0 và truyền quantity vào $.post
function updateCartQuantity(pid, size, action, qty = 0) {
    $.post(contextPath + '/customer/update-cart', {
        product_id: pid,
        size: size,
        action: action,
        quantity: qty // Đẩy con số khách hàng vừa gõ xuống Java
    }, function() {
        refreshCartUI(true);
    }).fail(function() {
        showToast('✗ Lỗi cập nhật số lượng', "error");
    });
}

function refreshCartUI(openSidebar = false) {
    if (window.location.pathname.includes('/customer/cart')) {
        window.location.reload();
        return;
    }

    const refreshUrl = window.location.href + (window.location.href.includes('?') ? '&' : '?') + "t=" + new Date().getTime();

    fetch(refreshUrl)
        .then(response => response.text())
        .then(htmlData => {
            const parser = new DOMParser();
            const doc = parser.parseFromString(htmlData, "text/html");

            const newItemsElement = doc.getElementById('miniCartItems');
            const newTotalWrapperElement = doc.getElementById('miniCartTotalWrapper');

            if (newItemsElement) {
                document.getElementById('miniCartItems').innerHTML = newItemsElement.innerHTML;
            }
            if (newTotalWrapperElement) {
                document.getElementById('miniCartTotalWrapper').innerHTML = newTotalWrapperElement.innerHTML;
            }

            updateCartBadge();

            if (openSidebar) {
                setCartDrawerOpen(true);
            }
        })
        .catch(error => console.error('Lỗi khi cập nhật giỏ hàng:', error));
}

function deleteCartItem(pid, size) {
    $.post(contextPath + '/customer/cart-delete-item', {
        productId: pid,
        size: size
    }, function() {
        showToast('! Đã xóa sản phẩm khỏi giỏ hàng', "success");
        refreshCartUI(true);
    });
}

function updateCartBadge() {
    let rowCount = $('#miniCartItems .cart-item').length;
    if ($('#miniCartItems .mini-cart-empty').length > 0) rowCount = 0;
    $('#cartBadge').text(rowCount);
}

// ========== TOAST ENGINE ==========
function showToast(message, type = "info") {
    UI.toast(message, type);
}