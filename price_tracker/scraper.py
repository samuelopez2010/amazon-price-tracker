import requests
import random
import logging
from bs4 import BeautifulSoup, Tag
from typing import Dict, Optional, Any
from decimal import Decimal
from .utils import clean_price

logger = logging.getLogger(__name__)

class PriceScraper:
    USER_AGENTS = [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/14.0.3 Safari/605.1.15",
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/92.0.4515.107 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:90.0) Gecko/20100101 Firefox/90.0",
        "Mozilla/5.0 (iPhone; CPU iPhone OS 14_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/14.0 Mobile/15E148 Safari/604.1"
    ]

    def _get_headers(self) -> Dict[str, str]:
        return {
            "User-Agent": random.choice(self.USER_AGENTS),
            "Accept-Language": "en-US,en;q=0.9",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Referer": "https://www.google.com/"
        }

    def scrape(self, url: str) -> Dict[str, Any]:
        """
        Scrapes the product URL and returns a dictionary with 'price', 'title', and 'image_url'.
        Raises Exception if scraping fails.
        """
        try:
            response = requests.get(url, headers=self._get_headers(), timeout=10)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            if "amazon" in url.lower():
                return self._parse_amazon(soup, url)
            elif "mercadolibre" in url.lower():
                return self._parse_mercadolibre(soup, url)
            else:
                raise ValueError("Unsupported domain. Only Amazon and Mercado Libre are supported.")
                
        except requests.RequestException as e:
            logger.error(f"Network error scraping {url}: {e}")
            raise
        except Exception as e:
            logger.error(f"Error scraping {url}: {e}")
            raise

    def _parse_amazon(self, soup: BeautifulSoup, url: str) -> Dict[str, Any]:
        title = "Unknown Product"
        title_selectors = [
            '#productTitle',
            '#title',
            'h1#title',
            '#landingImage', # fallback to image alt if possible, or meta
        ]
        
        for selector in title_selectors:
            tag = soup.select_one(selector)
            if tag:
                if tag.name == 'img':
                     if tag.get('alt'):
                         title = tag.get('alt').strip()
                         break
                else:
                    text = tag.get_text(strip=True)
                    if text:
                        title = text
                        break
        
        if title == "Unknown Product":
            # Try meta tags
            meta_title = soup.select_one('meta[name="title"]') or soup.select_one('meta[property="og:title"]')
            if meta_title and meta_title.get('content'):
                title = meta_title.get('content').strip()
        
        if title == "Unknown Product":
             # Fallback to <title> tag
             if soup.title:
                 title = soup.title.get_text(strip=True).replace('Amazon.com: ', '').replace(' : Video Games', '')

        # Price selectors - Amazon has many
        price = None
        
        # Priority 1: Main price blocks
        price_selectors = [
            '.priceToPay span.a-offscreen',              # High priority for main price
            'span.aok-offscreen',                        # User-found selector (often hidden but contains correct price)
            '#corePriceDisplay_desktop_feature_div .a-price.a-text-price span.a-offscreen', 
            'div#corePrice_feature_div span.a-price.a-text-price span.a-offscreen',
            'span.a-price span.a-offscreen',             # Modern standard
            '#corePrice_feature_div .a-offscreen',       # Feature div standard
            '#corePriceDisplay_desktop_feature_div .a-offscreen', # Desktop feature div
            '#priceblock_ourprice',                      # Legacy
            '#priceblock_dealprice',                     # Legacy deal
            '#priceblock_saleprice',                     # Legacy sale
            '.apexPriceToPay .a-offscreen',              # Apex price
            '.offer-price',                              # 3rd party
            '#buyNewSection .a-color-price',             # Books/Media
        ]
        
        for selector in price_selectors:
            try:
                element = soup.select_one(selector)
                if element:
                    price_text = element.get_text(strip=True)
                    cleaned = clean_price(price_text)
                    if cleaned and cleaned > 0:
                        price = cleaned
                        break
            except Exception:
                continue
                
        # Priority 2: Split price (Whole + Fraction) if a-offscreen fails
        if not price:
            try:
                whole = soup.select_one('span.a-price-whole')
                fraction = soup.select_one('span.a-price-fraction')
                if whole:
                    price_text = whole.get_text(strip=True).replace('.', '').replace(',', '')
                    if fraction:
                       price_text += "." + fraction.get_text(strip=True)
                    price = clean_price(price_text)
            except Exception:
                pass
        
        # Fallback image
        image_url = None
        img_tag = soup.select_one('#landingImage')
        if img_tag:
             # creating a simple way to get the image, Amazon stores dynamic dict in data-a-dynamic-image
             # but src usually works for the main image
             image_url = img_tag.get('src')

        if price is None:
             raise ValueError(f"Could not extract price from Amazon URL: {url}")

        return {
            'title': title,
            'price': price,
            'image_url': image_url
        }

    def _parse_mercadolibre(self, soup: BeautifulSoup, url: str) -> Dict[str, Any]:
        title_tag = soup.select_one('.ui-pdp-title')
        title = title_tag.get_text(strip=True) if title_tag else "Unknown Product"

        price = None
        # Mercado Libre new layout
        price_container = soup.select_one('.ui-pdp-price__second-line')
        if price_container:
            # Look for the price inside this container
            # often structure: .andes-money-amount > .andes-money-amount__fraction
            price_element = price_container.select_one('.andes-money-amount__fraction')
            if price_element:
                price_text = price_element.get_text(strip=True)
                # Check for cents
                cents_element = price_container.select_one('.andes-money-amount__cents')
                if cents_element:
                    price_text += "," + cents_element.get_text(strip=True) # ML uses comma often in South America, but let clean_price handle
                
                price = clean_price(price_text)

        # Fallback old layout or different variations
        if not price:
             # Try generic meta price
             meta_price = soup.select_one('meta[itemprop="price"]')
             if meta_price:
                 price = clean_price(meta_price.get('content'))

        image_url = None
        # Try getting the first image from gallery
        img_tag = soup.select_one('.ui-pdp-gallery__figure__image') 
        if img_tag:
            image_url = img_tag.get('src')
            if not image_url:
                image_url = img_tag.get('data-src')

        if price is None:
            raise ValueError(f"Could not extract price from Mercado Libre URL: {url}")

        return {
            'title': title,
            'price': price,
            'image_url': image_url
        }
