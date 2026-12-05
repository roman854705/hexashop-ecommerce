from django.shortcuts import render, get_object_or_404, redirect
from django.http import HttpResponse, JsonResponse
from django.template import loader
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.db.models import Sum
from django.utils.http import url_has_allowed_host_and_scheme
from own_app.models import Item, Cart, CartItem, Order, OrderItem
import os






def index(request):
    cart = get_or_create_cart(request)
    cart_count = CartItem.objects.filter(cart=cart).aggregate(Sum('quantity'))['quantity__sum'] or 0
    items = Item.objects.all()
    item = Item.objects.filter(name='New Green Jacket').first() or items.first()
    return render(request, 'index.html', {'cart_count': cart_count, 'items': items, 'item': item})

def home(request):
    return index(request)

def about(request):
    cart = get_or_create_cart(request)
    cart_count = CartItem.objects.filter(cart=cart).aggregate(Sum('quantity'))['quantity__sum'] or 0
    return render(request, 'about.html', {'cart_count': cart_count})

def contact(request):
    cart = get_or_create_cart(request)
    cart_count = CartItem.objects.filter(cart=cart).aggregate(Sum('quantity'))['quantity__sum'] or 0
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        email = request.POST.get('email', '').strip()
        message_text = request.POST.get('message', '').strip()
        if name and email and message_text:
            messages.success(request, "Thank you for your message! We will get back to you soon.")
        else:
            messages.error(request, "Please fill in all fields.")
        return redirect('contact')
    return render(request, 'contact.html', {'cart_count': cart_count})

def products(request):
    cart = get_or_create_cart(request)
    cart_count = CartItem.objects.filter(cart=cart).aggregate(Sum('quantity'))['quantity__sum'] or 0
    items = Item.objects.all()
    return render(request, 'products.html', {'cart_count': cart_count, 'items': items})

def single_product(request, id):
    cart = get_or_create_cart(request)
    cart_count = CartItem.objects.filter(cart=cart).aggregate(Sum('quantity'))['quantity__sum'] or 0
    cart_items = CartItem.objects.filter(cart=cart)
    total = sum(item.total_price for item in cart_items)
    item = get_object_or_404(Item, id=id)
    return render(request, 'single-product.html', {'cart_count': cart_count, 'item': item, 'cart_items': cart_items, 'total': total})

def get_or_create_cart(request):
    if request.user.is_authenticated:
        cart, created = Cart.objects.get_or_create(user=request.user)
    else:
        session_key = request.session.session_key
        if not session_key:
            request.session.create()
            session_key = request.session.session_key
        cart, created = Cart.objects.get_or_create(session_key=session_key)
    return cart

def add_to_cart(request, item_id):
    item = get_object_or_404(Item, id=item_id)
    cart = get_or_create_cart(request)
    raw_qty = request.POST.get('quantity') or request.GET.get('quantity') or 1
    try:
        quantity = max(1, int(raw_qty))
    except (ValueError, TypeError):
        quantity = 1
    cart_item, created = CartItem.objects.get_or_create(cart=cart, item=item, defaults={'quantity': quantity})
    if not created:
        cart_item.quantity += quantity
        cart_item.save()
    messages.success(request, f"{item.name} added to cart.")
    return redirect('view_cart')

def view_cart(request):
    cart = get_or_create_cart(request)
    cart_items = CartItem.objects.filter(cart=cart)
    total = sum(item.total_price for item in cart_items)
    cart_count = CartItem.objects.filter(cart=cart).aggregate(Sum('quantity'))['quantity__sum'] or 0
    return render(request, 'cart.html', {'cart_items': cart_items, 'total': total, 'cart_count': cart_count})

def remove_from_cart(request, item_id):
    item = get_object_or_404(Item, id=item_id)
    cart = get_or_create_cart(request)
    try:
        cart_item = CartItem.objects.get(cart=cart, item=item)
        cart_item.delete()
        messages.success(request, f"{item.name} removed from cart.")
    except CartItem.DoesNotExist:
        messages.error(request, "Item not in cart.")
    return redirect('view_cart')

def update_cart_item(request, item_id):
    if request.method == 'POST':
        try:
            quantity = int(request.POST.get('quantity', 1))
        except (ValueError, TypeError):
            messages.error(request, "Invalid quantity.")
            return redirect('view_cart')
        item = get_object_or_404(Item, id=item_id)
        cart = get_or_create_cart(request)
        if quantity > 0:
            cart_item, created = CartItem.objects.get_or_create(cart=cart, item=item, defaults={'quantity': quantity})
            if not created:
                cart_item.quantity = quantity
                cart_item.save()
            messages.success(request, f"Updated {item.name} quantity.")
        else:
            CartItem.objects.filter(cart=cart, item=item).delete()
            messages.success(request, f"{item.name} removed from cart.")
        return redirect('view_cart')
    return redirect('view_cart')

@login_required
def checkout(request):
    cart = get_or_create_cart(request)
    cart_items = CartItem.objects.filter(cart=cart)
    if not cart_items.exists():
        messages.error(request, "Your cart is empty.")
        return redirect('view_cart')
    total = sum(item.total_price for item in cart_items)
    cart_count = CartItem.objects.filter(cart=cart).aggregate(Sum('quantity'))['quantity__sum'] or 0
    if request.method == 'POST':
        # Create order
        order = Order.objects.create(user=request.user, total_amount=total)
        for cart_item in cart_items:
            OrderItem.objects.create(
                order=order,
                item=cart_item.item,
                quantity=cart_item.quantity,
                price=cart_item.item.price
            )
        # Clear cart
        cart_items.delete()
        messages.success(request, "Order placed successfully!")
        return redirect('order_confirmation', order_id=order.id)
    return render(request, 'checkout.html', {'cart_items': cart_items, 'total': total, 'cart_count': cart_count})

@login_required
def order_confirmation(request, order_id):
    order = get_object_or_404(Order, id=order_id, user=request.user)
    cart = get_or_create_cart(request)
    cart_count = CartItem.objects.filter(cart=cart).aggregate(Sum('quantity'))['quantity__sum'] or 0
    return render(request, 'order_confirmation.html', {'order': order, 'cart_count': cart_count})

def _merge_session_cart(user, session_key):
    """Merge any anonymous session cart items into the authenticated user's cart."""
    if not session_key:
        return
    anon_cart = Cart.objects.filter(session_key=session_key, user__isnull=True).first()
    if not anon_cart:
        return
    user_cart, _ = Cart.objects.get_or_create(user=user)
    for anon_item in CartItem.objects.filter(cart=anon_cart):
        user_item, created = CartItem.objects.get_or_create(
            cart=user_cart,
            item=anon_item.item,
            defaults={'quantity': anon_item.quantity},
        )
        if not created:
            user_item.quantity += anon_item.quantity
            user_item.save()
    anon_cart.delete()

def login_view(request):
    next_url = request.POST.get('next') or request.GET.get('next')
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        session_key = request.session.session_key
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            _merge_session_cart(user, session_key)
            messages.success(request, "Logged in successfully!")
            if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
                return redirect(next_url)
            return redirect('profile')
        else:
            messages.error(request, "Invalid username or password.")
    return render(request, 'login.html', {'next': next_url})

def signup_view(request):
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '')
        confirm_password = request.POST.get('confirm_password', '')
        if not username or not email or not password:
            messages.error(request, "All fields are required.")
        elif password == confirm_password:
            if User.objects.filter(username=username).exists():
                messages.error(request, "Username already exists.")
            elif User.objects.filter(email=email).exists():
                messages.error(request, "Email already exists.")
            else:
                user = User.objects.create_user(username=username, email=email, password=password)
                user.save()
                messages.success(request, "Account created successfully! Please log in.")
                return redirect('login')
        else:
            messages.error(request, "Passwords do not match.")
    return render(request, 'signup.html')

def logout_view(request):
    logout(request)
    messages.success(request, "Logged out successfully!")
    return redirect('index')

@login_required
def profile(request):
    cart = get_or_create_cart(request)
    cart_count = CartItem.objects.filter(cart=cart).aggregate(Sum('quantity'))['quantity__sum'] or 0
    orders = Order.objects.filter(user=request.user).order_by('-created_at')
    return render(request, 'profile.html', {'user': request.user, 'cart_count': cart_count, 'orders': orders})
