from celery import shared_task
from django.utils import timezone
from django.core.mail import send_mail
from django.conf import settings
from .models import Product, PriceHistory
from .scraper import PriceScraper
import logging

logger = logging.getLogger(__name__)

@shared_task(name="check_prices")
def check_prices():
    """
    Celery task to check prices for all active products.
    Scrapes the current price, updates history, and triggers notifications if needed.
    """
    scraper = PriceScraper()
    active_products = Product.objects.filter(is_active=True)

    for product in active_products:
        try:
            logger.info(f"Checking price for: {product.title}")
            data = scraper.scrape(product.url)
            new_price = data['price']
            
            # Create price history record
            PriceHistory.objects.create(
                product=product,
                price=new_price
            )

            # Check if notification is needed
            # Notify if:
            # 1. Price is below target
            # 2. AND (Last notification never sent OR Price dropped lower than current stored price)
            # Note: We must compare with old_price BEFORE updating product.current_price
            
            old_price = product.current_price
            should_notify = False

            if new_price and new_price <= product.target_price:
                if product.last_notification_sent is None:
                    should_notify = True
                elif old_price and new_price < old_price:
                    # Price dropped further
                    should_notify = True
            
            if should_notify:
                send_price_drop_email(product, new_price)
                product.last_notification_sent = timezone.now()

            # Update product details
            product.current_price = new_price
            if data.get('image_url'):
                product.image_url = data['image_url']
            
            # Update title if it was placeholder/unknown? Optional.
            # product.title = data['title'] 
            
            product.save()

        except Exception as e:
            logger.error(f"Failed to check price for product {product.id}: {e}")
            # Optionally disable product if fails repeatedly?

def send_price_drop_email(product, new_price):
    """
    Sends a simple email notification to the user.
    """
    subject = f"Price Drop Alert: {product.title}"
    message = f"Good news! {product.title} dropped to ${new_price}.\n\nTarget Price: ${product.target_price}\nLink: {product.url}"
    recipient_list = [product.user.email]
    
    try:
        send_mail(
            subject=subject,
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=recipient_list,
            fail_silently=False,
        )
        logger.info(f"Notification sent for {product.title}")
    except Exception as e:
        logger.error(f"Failed to send email for {product.title}: {e}")
