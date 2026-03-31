from django.shortcuts import render, HttpResponse, redirect, get_object_or_404
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth.models import User
from django.db import IntegrityError
from django.db.models import Count, F, Q
from django.contrib.auth import authenticate, login, logout
from .models import Category, Product, ProductImage, Cart, CartItem, Order, OrderItem, Size, Colour
from django.contrib.auth.decorators import login_required
from django.contrib import messages
import razorpay

# Create your views here.
def home(request):
  c = Category.objects.annotate(
        # 1. Count products directly in this category
        direct_count=Count('products', distinct=True),
        
        # 2. Count products in categories that have THIS category as a parent
        child_count=Count('subcategories__products', distinct=True)
        
    ).annotate(
        # 3. Add them together for the final count
        total_products=F('direct_count') + F('child_count')
    )
  context = {"categories": c}
  trending_products = Product.objects.filter(is_trending=True)
  context["trending_products"] = trending_products
  return render(request, "index.html", context)

def shop(request):
    # 1. Fetch categories with counts
    categories = Category.objects.annotate(
        direct_count=Count('products', distinct=True),
        child_count=Count('subcategories__products', distinct=True)
    ).annotate(
        total_products=F('direct_count') + F('child_count')
    )

    products = Product.objects.all()

    # 2. Apply Category Filters
    selected_category_ids = request.GET.getlist('category')
    if selected_category_ids:
        products = products.filter(
            Q(category__id__in=selected_category_ids) | 
            Q(category__parent__id__in=selected_category_ids)
        ).distinct()

    # 3. Apply Sorting (NEW CODE)
    sort_by = request.GET.get('sort', 'latest') # Default to 'latest' if no sort is selected

    if sort_by == 'price_asc':
        products = products.order_by('price')
    elif sort_by == 'price_desc':
        products = products.order_by('-price')
    else:
        # Default fallback, assuming you want newest products first
        products = products.order_by('-created_at') 

    context = {
        "categories": categories,
        "products": products,
        "selected_categories": [int(i) for i in selected_category_ids],
        "current_sort": sort_by # Pass this to the template to update the UI
    }
    return render(request, "shop.html", context)

@login_required(login_url='login_url')
def cart(request):
  c = Category.objects.all()
  cart, created = Cart.objects.get_or_create(user=request.user)
  cart_items = cart.items.all()
  
  subtotal = cart.total_price
  shipping = 40.00 if subtotal > 0 else 0.00
  total = float(subtotal) + shipping
  
  context = {
      "categories": c,
      "cart_items": cart_items,
      "subtotal": subtotal,
      "shipping": shipping,
      "total": total
  }
  return render(request, "cart.html", context)

@login_required(login_url='login_url')
def add_to_cart(request, pid):
    product = get_object_or_404(Product, id=pid)
    quantity = int(request.POST.get('quantity', 1))
    size_id = request.POST.get('size')
    colour_id = request.POST.get('colour')
    
    cart, created = Cart.objects.get_or_create(user=request.user)
    
    # Check if item already exists in cart with same size/colour
    cart_item, created = CartItem.objects.get_or_create(
        cart=cart, 
        product=product,
        size_id=size_id if size_id else None,
        colour_id=colour_id if colour_id else None
    )
    
    if not created:
        cart_item.quantity += quantity
    else:
        cart_item.quantity = quantity
    
    cart_item.save()
    messages.success(request, f"{product.name} added to cart.")
    return redirect('cart_url')

@login_required(login_url='login_url')
def update_cart(request, item_id):
    cart_item = get_object_or_404(CartItem, id=item_id, cart__user=request.user)
    action = request.GET.get('action')
    
    if action == 'plus':
        cart_item.quantity += 1
    elif action == 'minus':
        if cart_item.quantity > 1:
            cart_item.quantity -= 1
        else:
            cart_item.delete()
            return redirect('cart_url')
    
    cart_item.save()
    return redirect('cart_url')

@login_required(login_url='login_url')
def remove_from_cart(request, item_id):
    cart_item = get_object_or_404(CartItem, id=item_id, cart__user=request.user)
    cart_item.delete()
    messages.info(request, "Item removed from cart.")
    return redirect('cart_url')

@login_required(login_url='login_url')
def checkout(request):
  c = Category.objects.all()
  cart, created = Cart.objects.get_or_create(user=request.user)
  cart_items = cart.items.all()
  
  if not cart_items:
      messages.warning(request, "Your cart is empty.")
      return redirect('shop_url')
      
  subtotal = cart.total_price
  shipping = 40.00
  total = float(subtotal) + shipping
  
  if request.method == "POST":
      # Process order
      order = Order.objects.create(
          user=request.user,
          first_name=request.POST.get('first_name'),
          last_name=request.POST.get('last_name'),
          email=request.POST.get('email'),
          mobile_no=request.POST.get('mobile_no'),
          address_line_1=request.POST.get('address_line_1'),
          address_line_2=request.POST.get('address_line_2'),
          country=request.POST.get('country'),
          city=request.POST.get('city'),
          state=request.POST.get('state'),
          zip_code=request.POST.get('zip_code'),
          subtotal=subtotal,
          shipping=shipping,
          total=total,
          payment_method=request.POST.get('payment', 'Direct Check')
      )
      
      # Create Order Items
      for item in cart_items:
          OrderItem.objects.create(
              order=order,
              product=item.product,
              price=item.product.discount_price if item.product.discount_price else item.product.price,
              quantity=item.quantity,
              size=item.size.name if item.size else None,
              colour=item.colour.name if item.colour else None
          )
      
      client = razorpay.Client(auth=("rzp_test_SX6XDbLkAiQTxb", "7nAJAS35oBgzSo8GF6gljNu7"))
      
      payment = client.order.create({
          "amount": int(total * 100), 
          "currency": "INR", 
          "payment_capture": "1"
      })
      
      order.razorpay_order_id = payment['id']
      order.save()
      
      context = {
          "payment": payment,
          "order": order
      }
      return render(request, "pay.html", context)

  context = {
      "categories": c,
      "cart_items": cart_items,
      "subtotal": subtotal,
      "shipping": shipping,
      "total": total
  }
  return render(request, "checkout.html", context)

def contact(request):
  c = Category.objects.all()
  context = {"categories": c}
  return render(request, "contact.html", context)

def product_details(request, pid):
  context = {}
  c = Category.objects.all()
  context["categories"] = c
  p = Product.objects.get(id=pid)
  context["product"] = p
  print(p)
  pi = ProductImage.objects.filter(product_id=pid)
  context["product_images"] = pi
  print(pi)
  return render(request, "detail.html", context)

def register(request):
  c = Category.objects.all()
  context = {"categories": c}
  if request.method == "POST":
    uname = request.POST["uname"].strip()
    uemail = request.POST["uemail"].strip()
    upass = request.POST["upass"]
    ucpass = request.POST["ucpass"]
    context = {}
    if uname == "" or uemail == "" or upass == "" or ucpass == "":
      context["errormsg"] = "Fields cannot be empty"
    elif upass != ucpass:
      context["errormsg"] = "Password & Confirm password do not match"
    else:
      fname = ""
      lname = ""
      if " " in uname:
        fname = uname.split(" ")[0]
        lname = uname.split(" ")[-1]
      try:
        u = User.objects.create(username=uemail, email=uemail, password=upass, first_name=fname, last_name=lname)
        u.set_password(upass)
        u.save()
        context["successmsg"] = "User registered successfully! Proceed to Login"
      except IntegrityError as e:
        context["errormsg"] = f"User already exists"
      except Exception as e:
        context["errormsg"] = f"Error: {e}"
    return render(request, "register.html", context)
  else:
    return render(request, "register.html", context)

def user_login(request):
  c = Category.objects.all()
  context = {"categories": c}
  if request.method == "POST":
    uemail = request.POST["uemail"]
    upass = request.POST["upass"]
    context = {}
    if uemail == "" or upass == "":
      context["errormsg"] = "Fields cannot be empty"
      return render(request, "login.html", context)
    else:
      u = authenticate(username=uemail, password=upass)
      # print(u)
      if u is not None:
        login(request, u)
        return redirect("/")
      else:
        context["errormsg"] = "Invalid username or password"
        return render(request, "login.html", context)
  else:
    return render(request, "login.html", context)

def user_logout(request):
  logout(request)
  return redirect('home_url')

@csrf_exempt
def paymenthandler(request):
    if request.method == "POST":
        try:
            payment_id = request.POST.get('razorpay_payment_id', '')
            razorpay_order_id = request.POST.get('razorpay_order_id', '')
            signature = request.POST.get('razorpay_signature', '')
            
            params_dict = {
                'razorpay_order_id': razorpay_order_id,
                'razorpay_payment_id': payment_id,
                'razorpay_signature': signature
            }
            
            client = razorpay.Client(auth=("rzp_test_SX6XDbLkAiQTxb", "7nAJAS35oBgzSo8GF6gljNu7"))
            
            # verify the payment signature.
            result = client.utility.verify_payment_signature(params_dict)
            if result is not None:
                try:
                    order = Order.objects.get(razorpay_order_id=razorpay_order_id)
                    order.razorpay_payment_id = payment_id
                    order.razorpay_payment_signature = signature
                    order.status = "Processing"
                    if order.user:
                        cart = Cart.objects.filter(user=order.user).first()
                        if cart:
                            cart.items.all().delete()
                    order.save()
                    messages.success(request, "Payment successful! Order placed.")
                    return redirect('home_url')
                except Order.DoesNotExist:
                    messages.error(request, "Order not found.")
                    return redirect('home_url')
            else:
                messages.error(request, "Payment signature verification failed.")
                return redirect('home_url')
        except Exception as e:
            messages.error(request, f"Payment failed: {e}")
            return redirect('home_url')
    else:
        return redirect('home_url')