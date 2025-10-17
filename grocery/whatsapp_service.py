import os
from twilio.rest import Client
from django.conf import settings
from django.template.loader import render_to_string
import logging

logger = logging.getLogger(__name__)

class WhatsAppService:
    """Simple WhatsApp messaging service"""
    
    def __init__(self):
        # Get credentials from settings
        self.account_sid = getattr(settings, 'TWILIO_ACCOUNT_SID', '')
        self.auth_token = getattr(settings, 'TWILIO_AUTH_TOKEN', '')
        self.whatsapp_from = getattr(settings, 'TWILIO_WHATSAPP_FROM', 'whatsapp:+14155238886')  # Twilio Sandbox default
        
        if self.account_sid and self.auth_token:
            self.client = Client(self.account_sid, self.auth_token)
        else:
            self.client = None
            logger.warning("WhatsApp service not configured. Add TWILIO credentials to settings.")
    
    def send_receipt(self, sale, customer_phone):
        """Send receipt via WhatsApp"""
        if not self.client:
            return False
        
        try:
            # Format phone number
            if not customer_phone.startswith('+'):
                customer_phone = '+91' + customer_phone  # Add India code
            
            # Create receipt message
            message = self._format_receipt(sale)
            
            # Send WhatsApp message
            message = self.client.messages.create(
                body=message,
                from_=self.whatsapp_from,
                to=f'whatsapp:{customer_phone}'
            )
            
            # Mark as sent
            sale.whatsapp_sent = True
            sale.whatsapp_sent_at = timezone.now()
            sale.save()
            
            return True
            
        except Exception as e:
            logger.error(f"WhatsApp send failed: {str(e)}")
            return False
    
    def _format_receipt(self, sale):
        """Format receipt for WhatsApp"""
        items_text = ""
        for item in sale.items.all():
            items_text += f"• {item.product.name} x{item.quantity} = ₹{item.total_price}\n"
        
        message = f"""
🛒 *{settings.STORE_NAME}*
📱 Receipt

Bill No: {sale.bill_number}
Date: {sale.created_at.strftime('%d/%m/%Y %I:%M %p')}

*Items:*
{items_text}
{'─' * 20}
Subtotal: ₹{sale.subtotal}
Discount: ₹{sale.discount_amount}
*Total: ₹{sale.total_amount}*

{f'🎁 Points Earned: {sale.points_earned}' if sale.points_earned > 0 else ''}
{f'✨ Points Redeemed: {sale.points_redeemed}' if sale.points_redeemed > 0 else ''}

Thank you for shopping with us! 😊
        """
        return message.strip()
    
    def send_low_stock_alert(self, products, recipient_phone):
        """Send low stock alert to owner/manager"""
        if not self.client or not products:
            return False
        
        try:
            items_text = ""
            for product in products[:10]:  # Limit to 10 items
                items_text += f"• {product.name}: {product.current_stock} {product.get_unit_display()} left\n"
            
            message = f"""
⚠️ *LOW STOCK ALERT*

The following items need reordering:

{items_text}

Please reorder soon to avoid stockout.

- {settings.STORE_NAME} POS System
            """
            
            if not recipient_phone.startswith('+'):
                recipient_phone = '+91' + recipient_phone
            
            self.client.messages.create(
                body=message.strip(),
                from_=self.whatsapp_from,
                to=f'whatsapp:{recipient_phone}'
            )
            return True
            
        except Exception as e:
            logger.error(f"Low stock alert failed: {str(e)}")
            return False
    
    def send_points_update(self, customer):
        """Send loyalty points update to customer"""
        if not self.client or not customer.whatsapp_enabled:
            return False
        
        try:
            message = f"""
🎁 *Loyalty Points Update*

Hi {customer.name}!

Your current points: *{customer.loyalty_points}*
Discount available: *₹{customer.get_discount_value()}*

Use your points on your next purchase!

- {settings.STORE_NAME}
            """
            
            phone = customer.phone
            if not phone.startswith('+'):
                phone = '+91' + phone
            
            self.client.messages.create(
                body=message.strip(),
                from_=self.whatsapp_from,
                to=f'whatsapp:{phone}'
            )
            return True
            
        except Exception as e:
            logger.error(f"Points update failed: {str(e)}")
            return False