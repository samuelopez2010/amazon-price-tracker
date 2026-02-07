from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.db.models import Avg, Max, Min
from .models import Product, PriceHistory
from .scraper import PriceScraper
from decimal import Decimal
import logging
import json

logger = logging.getLogger(__name__)

def dashboard(request):
    """
    Displays the dashboard with a list of tracked products.
    """
    # Assuming single user or no auth for MVP simplicity as before
    products = Product.objects.all()
    if request.user.is_authenticated:
        products = Product.objects.filter(user=request.user)
    
    return render(request, 'dashboard.html', {'products': products})

def product_detail(request, pk):
    """
    Displays detailed analysis for a product: History Chart, Metrics, AI Insight.
    """
    product = get_object_or_404(Product, pk=pk)
    history = product.price_history.all().order_by('timestamp')
    
    # Calculate Metrics
    aggregates = history.aggregate(
        min_price=Min('price'),
        max_price=Max('price'),
        avg_price=Avg('price')
    )
    
    # Prepare data for Chart.js
    dates = [h.timestamp.strftime('%b %d') for h in history]
    prices = [float(h.price) for h in history]
    
    # Simple "AI Insight" logic
    current = product.current_price
    avg = aggregates['avg_price'] or current
    insight = "Neutral"
    recommendation = "Hold"
    price_diff_pct = 0
    
    if current and avg:
        # avg is Decimal, current is Decimal
        price_diff_pct = ((current - avg) / avg) * 100
        # Use Decimal for multipliers to avoid TypeError
        if current < avg * Decimal('0.9'): # 10% below average
            insight = "Great time to buy! Price is significantly below average."
            recommendation = "Buy Now"
        elif current > avg * Decimal('1.1'):
            insight = "Price is currently high. We recommend waiting for a drop."
            recommendation = "Wait"
        else:
            insight = "Price is stable around the average."
            recommendation = "Monitor"

    context = {
        'product': product,
        'min_price': aggregates['min_price'],
        'max_price': aggregates['max_price'],
        'avg_price': aggregates['avg_price'],
        'price_diff_pct': price_diff_pct,
        'chart_labels': json.dumps(dates),
        'chart_data': json.dumps(prices),
        'insight': insight,
        'recommendation': recommendation
    }
    return render(request, 'product_detail.html', context)

def add_product(request):
    if request.method == 'POST':
        url = request.POST.get('url')
        target_price = request.POST.get('target_price')
        
        if url and target_price:
            try:
                # Scrape initial data
                scraper = PriceScraper()
                data = scraper.scrape(url)
                
                from django.contrib.auth import get_user_model
                User = get_user_model()
                user = request.user if request.user.is_authenticated else User.objects.first()
                if not user:
                    user = User.objects.create_user(username='admin', email='admin@example.com', password='adminpassword')

                p = Product.objects.create(
                    user=user,
                    url=url,
                    title=data['title'],
                    current_price=data['price'],
                    target_price=target_price,
                    image_url=data.get('image_url')
                )
                
                # Create initial history point
                PriceHistory.objects.create(product=p, price=data['price'])

                messages.success(request, f"Started tracking: {data['title']}")
                return redirect('dashboard')
            except Exception as e:
                logger.error(f"Error adding product: {e}")
                messages.error(request, f"Error adding product: {e}")
    
    return render(request, 'add_product.html')

def delete_product(request, pk):
    product = get_object_or_404(Product, pk=pk)
    if request.method == 'POST':
        product.delete()
        messages.success(request, "Product deleted.")
        return redirect('dashboard')
    
    return render(request, 'delete_confirm.html', {'product': product})

def verify_price(request, pk):
    """
    Manually triggers a scrape for the given product to update its price and title.
    """
    product = get_object_or_404(Product, pk=pk)
    try:
        scraper = PriceScraper()
        data = scraper.scrape(product.url)
        
        # Update product details
        product.current_price = data['price']
        if data['title'] != "Unknown Product":
            product.title = data['title']
        if data['image_url']:
            product.image_url = data['image_url']
        product.save()
        
        # Add history entry
        PriceHistory.objects.create(product=product, price=data['price'])
        
        messages.success(request, f"Price updated: ${data['price']}")
    except Exception as e:
        logger.error(f"Error updating price for {product.title}: {e}")
        messages.error(request, f"Failed to update price: {e}")
        
from django.http import JsonResponse

def preview_product(request):
    """
    API endpoint to scrape and return product details (title, price, image) for a given URL.
    Called via AJAX from the Add Product modal.
    """
    url = request.GET.get('url')
    if not url:
        return JsonResponse({'error': 'URL is required'}, status=400)
    
    try:
        scraper = PriceScraper()
        data = scraper.scrape(url)
        return JsonResponse(data)
    except Exception as e:
        logger.error(f"Error previewing product: {e}")
        return JsonResponse({'error': str(e)}, status=500)
