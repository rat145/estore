from django.urls import path
from . import views
from django.conf.urls.static import static
from estore_project import settings

urlpatterns = [
    path("", views.home, name="home_url"),
    path("shop", views.shop, name="shop_url"),
    path("cart", views.cart, name="cart_url"),
    path("add-to-cart/<int:pid>/", views.add_to_cart, name="add_to_cart_url"),
    path("update-cart/<int:item_id>/", views.update_cart, name="update_cart_url"),
    path("remove-from-cart/<int:item_id>/", views.remove_from_cart, name="remove_from_cart_url"),
    path("checkout", views.checkout, name="checkout_url"),
    path("contact", views.contact, name="contact_url"),
    path("product-details/<int:pid>", views.product_details, name="product_details_url"),
    path("register", views.register, name="register_url"),
    path("login", views.user_login, name="login_url"),
    path("logout", views.user_logout, name="logout_url"),
    path("paymenthandler/", views.paymenthandler, name="paymenthandler_url")
]

urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
