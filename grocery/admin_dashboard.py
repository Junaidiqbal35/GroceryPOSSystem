# grocery/admin_dashboard.py
"""Dashboard callback for Unfold admin"""

from django.db.models import Sum, Count, F
from django.utils import timezone
from datetime import timedelta
import logging

logger = logging.getLogger(__name__)

def dashboard_callback(request, context):
    """Add custom data to admin dashboard"""
    try:
        from grocery.models import Sale, Product
        
        today = timezone.now().date()
        
        # Today's stats
        today_sales = Sale.objects.filter(
            created_at__date=today,
            is_void=False
        ).aggregate(
            count=Count('id'),
            total=Sum('total_amount')
        )
        
        # Low stock products count - safely handle if Product doesn't have all fields yet
        try:
            low_stock_count = Product.objects.filter(
                current_stock__lte=F('low_stock_threshold')
            ).count()
        except Exception as e:
            low_stock_count = 0
            logger.debug(f"Low stock count failed: {e}")
        
        # Weekly comparison
        last_week = today - timedelta(days=7)
        weekly_sales = Sale.objects.filter(
            created_at__date__gte=last_week,
            is_void=False
        ).aggregate(
            total=Sum('total_amount')
        )
        
        # Yesterday's sales for comparison
        yesterday = today - timedelta(days=1)
        yesterday_sales = Sale.objects.filter(
            created_at__date=yesterday,
            is_void=False
        ).aggregate(
            total=Sum('total_amount')
        )
        
        context.update({
            "dashboard_stats": {
                "today_sales": today_sales.get('total') or 0,
                "today_count": today_sales.get('count') or 0,
                "yesterday_sales": yesterday_sales.get('total') or 0,
                "low_stock": low_stock_count,
                "weekly_sales": weekly_sales.get('total') or 0,
            }
        })
        
    except ImportError as e:
        logger.error(f"Dashboard callback import error: {e}")
        context.update({
            "dashboard_stats": {
                "error": "Dashboard data unavailable"
            }
        })
    except Exception as e:
        logger.error(f"Dashboard callback error: {e}")
        context.update({
            "dashboard_stats": {
                "error": "Dashboard data unavailable"
            }
        })
    
    return context