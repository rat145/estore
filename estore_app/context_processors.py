from .models import Category, Cart

def global_context(request):
    categories = Category.objects.all()
    cart_count = 0
    if request.user.is_authenticated:
        cart, created = Cart.objects.get_or_create(user=request.user)
        cart_count = sum(item.quantity for item in cart.items.all())
    
    return {
        'categories': categories,
        'cart_count': cart_count,
    }