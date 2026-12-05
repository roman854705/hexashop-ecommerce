from pathlib import Path
from django.conf import settings
from django.db import models
from django.contrib.auth.models import User
from django.templatetags.static import static

class Item(models.Model):
    name = models.CharField(max_length=100)
    description = models.TextField()
    price = models.DecimalField(max_digits=10, decimal_places=2)
    image = models.ImageField(upload_to='images/', blank=True, null=True)

    def __str__(self):
        return self.name

    @property
    def image_url(self):
        """Return a valid static or media URL for the item image."""
        if not self.image:
            return static('images/single-product-01.jpg')
        name = self.image.name.lstrip('/')
        if (Path(settings.MEDIA_ROOT) / name).is_file():
            return self.image.url
        if (Path(settings.BASE_DIR) / 'static' / name).is_file():
            return static(name)
        if (Path(settings.BASE_DIR) / 'static' / 'images' / name).is_file():
            return static(f'images/{name}')
        return static('images/single-product-01.jpg')

class Category(models.Model):
    title = models.CharField(max_length=100)
    items = models.ManyToManyField(Item, related_name='categories')

    def __str__(self):
        return self.title

class Cart(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, null=True, blank=True)  # For logged-in users
    session_key = models.CharField(max_length=40, null=True, blank=True)  # For anonymous users
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Cart {self.id} - {self.user if self.user else 'Anonymous'}"

class CartItem(models.Model):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE)
    item = models.ForeignKey(Item, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField(default=1)

    def __str__(self):
        return f"{self.quantity} x {self.item.name} in Cart {self.cart.id}"

    @property
    def total_price(self):
        return self.quantity * self.item.price

class Order(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('shipped', 'Shipped'),
        ('delivered', 'Delivered'),
        ('cancelled', 'Cancelled'),
    ]
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    total_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        username = self.user.username if self.user else 'Guest'
        return f"Order {self.id} - {username} - {self.status}"

class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE)
    item = models.ForeignKey(Item, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField(default=1)
    price = models.DecimalField(max_digits=10, decimal_places=2, default=0)  # Price at time of order

    def __str__(self):
        return f"{self.quantity} x {self.item.name} in Order {self.order.id}"

    @property
    def total_price(self):
        return self.quantity * self.price