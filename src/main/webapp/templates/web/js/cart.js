const contextPath = window.APP_CONTEXT || '';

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

    $(document).on('click', '.btn-qty-up', function() {
        const pid = $(this).attr('data-product-id');
        const size = $(this).attr('data-product-size');
        const $input = $(this).closest('.item-quantity-control').find('.qty-input-manual');
        const currentQty = parseInt($input.val()) || 1;
        const maxQty = parseInt($(this).attr('data-product-max')) || 0;

        if (currentQty < maxQty) {
            updateCartQuantity(pid, size, 'up');
        } else {
            UI.toast("Kho chỉ còn tối đa " + maxQty + " sản phẩm!", "warning");
        }
    });

    $(document).on('click', '.btn-qty-down', function() {
        const pid = $(this).attr('data-product-id');
        const size = $(this).attr('data-product-size');
        const $input = $(this).closest('.item-quantity-control').find('.qty-input-manual');
        const currentQty = parseInt($input.val()) || 1;

        if (currentQty <= 1) {
            UI.toast("Đã xóa sản phẩm khỏi giỏ hàng", "success");
        }
        updateCartQuantity(pid, size, 'down');
    });

    $(document).on('input', '.qty-input-manual', function() {
        let val = parseInt($(this).val());
        const maxQty = parseInt($(this).attr('data-product-max')) || 0;

        if (!isNaN(val)) {
            if (val > maxQty) {
                UI.toast("Kho chỉ còn tối đa " + maxQty + " sản phẩm!", "warning");
                $(this).val(maxQty); // Ép lùi về số max của kho ngay lập tức
            }
        }
    });

    $(document).on('keypress', '.qty-input-manual', function(e) {
        if (e.which === 13) {
            e.preventDefault();
            $(this).blur();
        }
    });

    $(document).on('change', '.qty-input-manual', function() {
        const pid = $(this).attr('data-product-id');
        const size = $(this).attr('data-product-size');
        let val = parseInt($(this).val());
        const maxQty = parseInt($(this).attr('data-product-max')) || 0;

        if (isNaN(val) || val < 1) {
            val = 1;
            $(this).val(val);
        }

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


function updateCartQuantity(pid, size, action, qty = 0) {
    $.post(contextPath + '/customer/update-cart', {
        product_id: pid,
        size: size,
        action: action,
        quantity: qty
    }, function() {
        refreshCartUI(true);
    }).fail(function() {
        UI.toast("Lỗi cập nhật số lượng", "error");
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
        UI.toast("Đã xóa sản phẩm khỏi giỏ hàng", "success");
        refreshCartUI(true);
    });
}

function updateCartBadge() {
    let rowCount = $('#miniCartItems .cart-item').length;
    if ($('#miniCartItems .mini-cart-empty').length > 0) rowCount = 0;
    $('#cartBadge').text(rowCount);
}

