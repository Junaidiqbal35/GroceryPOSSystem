from django.db.models import Sum, Count, Avg, F, Q, DecimalField
from django.db.models.functions import TruncDate, TruncMonth, ExtractWeek
from django.utils import timezone
from django.http import HttpResponse
from datetime import datetime, timedelta
from decimal import Decimal
import calendar
import io
import base64

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, mm
from reportlab.lib.enums import TA_CENTER, TA_RIGHT, TA_LEFT, TA_JUSTIFY
from reportlab.platypus import (
    SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer,
    PageBreak, Image, KeepTogether, Frame, PageTemplate, FrameBreak
)
from reportlab.graphics.shapes import Drawing, Line, Rect
from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.charts.piecharts import Pie
from reportlab.graphics.charts.linecharts import HorizontalLineChart
from reportlab.graphics.widgets.markers import makeMarker
from reportlab.platypus.tableofcontents import TableOfContents
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor, black, white, grey

import matplotlib
matplotlib.use('Agg')  # Use non-interactive backend
import matplotlib.pyplot as plt
from io import BytesIO

from .models import Sale, SaleItem, Product, Category, PurchaseOrder, StockMovement

class FinancialReportGenerator:
    def __init__(self, month, year):
        self.month = month
        self.year = year
        self.start_date = datetime(year, month, 1)
        
        # Calculate end date (last day of month)
        if month == 12:
            self.end_date = datetime(year + 1, 1, 1) - timedelta(days=1)
        else:
            self.end_date = datetime(year, month + 1, 1) - timedelta(days=1)
        
        # Store colors
        self.primary_color = HexColor('#2563eb')  # Blue
        self.secondary_color = HexColor('#10b981')  # Green
        self.danger_color = HexColor('#ef4444')  # Red
        self.warning_color = HexColor('#f59e0b')  # Yellow
        
        # Initialize styles
        self.styles = getSampleStyleSheet()
        self._setup_custom_styles()
    
    def _setup_custom_styles(self):
        """Setup custom paragraph styles"""
        # Title style
        self.styles.add(ParagraphStyle(
            name='CustomTitle',
            parent=self.styles['Title'],
            fontSize=24,
            textColor=self.primary_color,
            spaceAfter=30,
            alignment=TA_CENTER
        ))
        
        # Subtitle style
        self.styles.add(ParagraphStyle(
            name='Subtitle',
            parent=self.styles['Heading2'],
            fontSize=14,
            textColor=grey,
            alignment=TA_CENTER,
            spaceAfter=20
        ))
        
        # Section Header
        self.styles.add(ParagraphStyle(
            name='SectionHeader',
            parent=self.styles['Heading1'],
            fontSize=16,
            textColor=self.primary_color,
            spaceAfter=12,
            spaceBefore=20
        ))
        
        # Metric style
        self.styles.add(ParagraphStyle(
            name='MetricValue',
            parent=self.styles['Normal'],
            fontSize=20,
            textColor=self.secondary_color,
            alignment=TA_CENTER
        ))
        
        # Footer style
        self.styles.add(ParagraphStyle(
            name='Footer',
            parent=self.styles['Normal'],
            fontSize=8,
            textColor=grey,
            alignment=TA_CENTER
        ))
    
    def get_financial_data(self):
        """Gather all financial data for the month"""
        # Sales data
        sales = Sale.objects.filter(
            created_at__range=[self.start_date, self.end_date + timedelta(days=1)],
            is_void=False
        )
        
        # Basic metrics
        total_sales = sales.aggregate(
            count=Count('id'),
            revenue=Sum('total_amount'),
            discount=Sum('discount_amount'),
            subtotal=Sum('subtotal')
        )
        
        # Daily sales
        daily_sales = sales.annotate(
            date=TruncDate('created_at')
        ).values('date').annotate(
            sales_count=Count('id'),
            revenue=Sum('total_amount')
        ).order_by('date')
        
        # Payment method breakdown
        payment_breakdown = sales.values('payment_method').annotate(
            count=Count('id'),
            total=Sum('total_amount')
        ).order_by('-total')
        
        # Category performance
        category_performance = SaleItem.objects.filter(
            sale__in=sales
        ).values(
            'product__category__name'
        ).annotate(
            quantity=Sum('quantity'),
            revenue=Sum('total_price'),
            items_sold=Count('id')
        ).order_by('-revenue')
        
        # Top products
        top_products = SaleItem.objects.filter(
            sale__in=sales
        ).values(
            'product__name', 'product__local_name'
        ).annotate(
            quantity_sold=Sum('quantity'),
            revenue=Sum('total_price'),
            times_sold=Count('id')
        ).order_by('-revenue')[:10]
        
        # Calculate costs and profits
        sale_items = SaleItem.objects.filter(sale__in=sales)
        total_cost = sale_items.aggregate(
            cost=Sum(F('quantity') * F('product__cost_price'), output_field=DecimalField())
        )['cost'] or Decimal('0')
        
        total_revenue = total_sales['revenue'] or Decimal('0')
        gross_profit = total_revenue - total_cost
        profit_margin = (gross_profit / total_revenue * 100) if total_revenue > 0 else 0
        
        # Stock movements
        stock_movements = StockMovement.objects.filter(
            created_at__range=[self.start_date, self.end_date + timedelta(days=1)]
        )
        
        # Purchase orders
        purchase_orders = PurchaseOrder.objects.filter(
            order_date__range=[self.start_date, self.end_date + timedelta(days=1)]
        )
        
        total_purchases = purchase_orders.aggregate(
            count=Count('id'),
            total=Sum('total_amount')
        )
        
        # Low stock products
        low_stock_products = Product.objects.filter(
            current_stock__lte=F('low_stock_threshold')
        ).order_by('current_stock')[:10]
        
        # Customer metrics
        customer_metrics = sales.exclude(
            customer_name__isnull=True
        ).exclude(
            customer_name__exact=''
        ).values('customer_name').annotate(
            purchase_count=Count('id'),
            total_spent=Sum('total_amount')
        ).order_by('-total_spent')[:10]
        
        # Hourly sales pattern
        hourly_sales = sales.extra(
            select={'hour': 'EXTRACT(hour FROM created_at)'}
        ).values('hour').annotate(
            count=Count('id'),
            revenue=Sum('total_amount')
        ).order_by('hour')
        
        return {
            'month': self.month,
            'year': self.year,
            'month_name': calendar.month_name[self.month],
            'total_sales': total_sales,
            'total_revenue': total_revenue,
            'total_cost': total_cost,
            'gross_profit': gross_profit,
            'profit_margin': profit_margin,
            'daily_sales': list(daily_sales),
            'payment_breakdown': list(payment_breakdown),
            'category_performance': list(category_performance),
            'top_products': list(top_products),
            'total_purchases': total_purchases,
            'low_stock_products': low_stock_products,
            'customer_metrics': list(customer_metrics),
            'hourly_sales': list(hourly_sales),
            'stock_movements': stock_movements,
        }
    
    def create_revenue_chart(self, daily_sales):
        """Create a revenue chart using matplotlib"""
        fig, ax = plt.subplots(figsize=(10, 4))
        
        dates = [d['date'].strftime('%d') for d in daily_sales]
        revenues = [float(d['revenue'] or 0) for d in daily_sales]
        
        ax.bar(dates, revenues, color='#2563eb', alpha=0.8)
        ax.set_xlabel('Day of Month')
        ax.set_ylabel('Revenue (₹)')
        ax.set_title(f'Daily Revenue - {calendar.month_name[self.month]} {self.year}')
        ax.grid(True, alpha=0.3)
        
        # Format y-axis
        ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, p: f'₹{x:,.0f}'))
        
        # Save to BytesIO
        img_buffer = BytesIO()
        plt.tight_layout()
        plt.savefig(img_buffer, format='png', dpi=100, bbox_inches='tight')
        img_buffer.seek(0)
        plt.close()
        
        return img_buffer
    
    def create_category_pie_chart(self, category_data):
        """Create category distribution pie chart"""
        fig, ax = plt.subplots(figsize=(8, 6))
        
        categories = [c['product__category__name'] for c in category_data[:6]]  # Top 6
        revenues = [float(c['revenue']) for c in category_data[:6]]
        
        colors_list = ['#2563eb', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6', '#ec4899']
        
        wedges, texts, autotexts = ax.pie(
            revenues, 
            labels=categories,
            autopct='%1.1f%%',
            colors=colors_list,
            startangle=90
        )
        
        ax.set_title(f'Revenue by Category - {calendar.month_name[self.month]} {self.year}')
        
        # Make percentage text bold
        for autotext in autotexts:
            autotext.set_color('white')
            autotext.set_weight('bold')
        
        img_buffer = BytesIO()
        plt.tight_layout()
        plt.savefig(img_buffer, format='png', dpi=100, bbox_inches='tight')
        img_buffer.seek(0)
        plt.close()
        
        return img_buffer
    
    def generate_pdf(self, response=None):
        """Generate the PDF report"""
        # Get financial data
        data = self.get_financial_data()
        
        # Create PDF
        if response is None:
            buffer = BytesIO()
            doc = SimpleDocTemplate(
                buffer,
                pagesize=A4,
                rightMargin=20*mm,
                leftMargin=20*mm,
                topMargin=20*mm,
                bottomMargin=20*mm
            )
        else:
            doc = SimpleDocTemplate(
                response,
                pagesize=A4,
                rightMargin=20*mm,
                leftMargin=20*mm,
                topMargin=20*mm,
                bottomMargin=20*mm
            )
        
        # Container for the 'Flowable' objects
        elements = []
        
        # Add header
        elements.append(Paragraph(
            f"Financial Report",
            self.styles['CustomTitle']
        ))
        
        elements.append(Paragraph(
            f"{data['month_name']} {data['year']}",
            self.styles['Subtitle']
        ))
        
        elements.append(Paragraph(
            f"Generated on {datetime.now().strftime('%B %d, %Y at %I:%M %p')}",
            self.styles['Footer']
        ))
        
        elements.append(Spacer(1, 20))
        
        # Executive Summary Section
        elements.append(Paragraph("Executive Summary", self.styles['SectionHeader']))
        
        # Key metrics table
        metrics_data = [
            ['Metric', 'Value', 'Status'],
            ['Total Revenue', f"₹{data['total_revenue']:,.2f}", 'Good' if data['total_revenue'] > 0 else 'Bad'],
            ['Total Sales', f"{data['total_sales']['count']} orders", 'Normal'],
            ['Gross Profit', f"₹{data['gross_profit']:,.2f}", 'Good' if data['gross_profit'] > 0 else 'Bad'],
            ['Profit Margin', f"{data['profit_margin']:.1f}%", 'Good' if data['profit_margin'] > 15 else 'Low'],
            ['Average Order Value', f"₹{(data['total_revenue']/data['total_sales']['count']) if data['total_sales']['count'] > 0 else 0:,.2f}", 'Normal'],
            ['Total Discount Given', f"₹{data['total_sales']['discount'] or 0:,.2f}", 'Normal'],
        ]
        
        metrics_table = Table(metrics_data, colWidths=[150, 150, 100])
        metrics_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), self.primary_color),
            ('TEXTCOLOR', (0, 0), (-1, 0), white),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 12),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [white, HexColor('#f3f4f6')]),
        ]))
        
        # Color code the status column
        for i in range(1, len(metrics_data)):
            status = metrics_data[i][2]
            if status == 'Good':
                metrics_table.setStyle(TableStyle([
                    ('TEXTCOLOR', (2, i), (2, i), self.secondary_color),
                    ('FONTNAME', (2, i), (2, i), 'Helvetica-Bold'),
                ]))
            elif status == 'Bad' or status == 'Low':
                metrics_table.setStyle(TableStyle([
                    ('TEXTCOLOR', (2, i), (2, i), self.danger_color),
                    ('FONTNAME', (2, i), (2, i), 'Helvetica-Bold'),
                ]))
        
        elements.append(metrics_table)
        elements.append(Spacer(1, 20))
        
        # Daily Revenue Chart
        elements.append(Paragraph("Daily Revenue Trend", self.styles['SectionHeader']))
        
        if data['daily_sales']:
            revenue_chart = self.create_revenue_chart(data['daily_sales'])
            img = Image(revenue_chart, width=450, height=180)
            elements.append(img)
        
        elements.append(Spacer(1, 20))
        
        # Payment Methods Breakdown
        elements.append(Paragraph("Payment Methods", self.styles['SectionHeader']))
        
        payment_data = [['Payment Method', 'Orders', 'Amount', 'Percentage']]
        total_payment_amount = sum(p['total'] for p in data['payment_breakdown'])
        
        for payment in data['payment_breakdown']:
            percentage = (payment['total'] / total_payment_amount * 100) if total_payment_amount > 0 else 0
            payment_data.append([
                payment['payment_method'],
                str(payment['count']),
                f"₹{payment['total']:,.2f}",
                f"{percentage:.1f}%"
            ])
        
        payment_table = Table(payment_data, colWidths=[120, 80, 120, 80])
        payment_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), self.primary_color),
            ('TEXTCOLOR', (0, 0), (-1, 0), white),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 11),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [white, HexColor('#f3f4f6')]),
        ]))
        elements.append(payment_table)
        
        # Page break for new section
        elements.append(PageBreak())
        
        # Category Performance
        elements.append(Paragraph("Category Performance", self.styles['SectionHeader']))
        
        if data['category_performance']:
            # Add pie chart
            category_chart = self.create_category_pie_chart(data['category_performance'])
            img = Image(category_chart, width=350, height=250)
            elements.append(img)
            
            elements.append(Spacer(1, 20))
            
            # Category table
            category_data = [['Category', 'Items Sold', 'Quantity', 'Revenue']]
            for cat in data['category_performance'][:8]:
                category_data.append([
                    cat['product__category__name'],
                    str(cat['items_sold']),
                    f"{cat['quantity']:.1f}",
                    f"₹{cat['revenue']:,.2f}"
                ])
            
            category_table = Table(category_data, colWidths=[150, 80, 80, 120])
            category_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), self.primary_color),
                ('TEXTCOLOR', (0, 0), (-1, 0), white),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 11),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [white, HexColor('#f3f4f6')]),
            ]))
            elements.append(category_table)
        
        elements.append(Spacer(1, 20))
        
        # Top Selling Products
        elements.append(Paragraph("Top 10 Best-Selling Products", self.styles['SectionHeader']))
        
        product_data = [['Rank', 'Product Name', 'Qty Sold', 'Revenue']]
        for idx, product in enumerate(data['top_products'], 1):
            name = product['product__name']
            if product['product__local_name']:
                name += f" ({product['product__local_name']})"
            product_data.append([
                str(idx),
                name[:40],  # Truncate long names
                f"{product['quantity_sold']:.1f}",
                f"₹{product['revenue']:,.2f}"
            ])
        
        product_table = Table(product_data, colWidths=[40, 220, 80, 100])
        product_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), self.primary_color),
            ('TEXTCOLOR', (0, 0), (-1, 0), white),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('ALIGN', (1, 1), (1, -1), 'LEFT'),  # Left align product names
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 11),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [white, HexColor('#f3f4f6')]),
        ]))
        
        # Highlight top 3
        for i in range(1, min(4, len(product_data))):
            product_table.setStyle(TableStyle([
                ('BACKGROUND', (0, i), (0, i), HexColor('#fbbf24')),
                ('FONTNAME', (0, i), (0, i), 'Helvetica-Bold'),
            ]))
        
        elements.append(product_table)
        
        # Page break
        elements.append(PageBreak())
        
        # Inventory Section
        elements.append(Paragraph("Inventory Management", self.styles['SectionHeader']))
        
        # Purchase Orders Summary
        elements.append(Paragraph("Purchase Orders", self.styles['Heading3']))
        purchase_summary = [
            ['Total Purchase Orders', str(data['total_purchases']['count'] or 0)],
            ['Total Purchase Value', f"₹{data['total_purchases']['total'] or 0:,.2f}"],
        ]
        
        purchase_table = Table(purchase_summary, colWidths=[200, 200])
        purchase_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), HexColor('#f3f4f6')),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('PADDING', (0, 0), (-1, -1), 10),
        ]))
        elements.append(purchase_table)
        
        elements.append(Spacer(1, 20))
        
        # Low Stock Alert
        elements.append(Paragraph("Low Stock Alert", self.styles['Heading3']))
        
        if data['low_stock_products']:
            low_stock_data = [['Product', 'Current Stock', 'Required', 'Status']]
            for product in data['low_stock_products'][:8]:
                status = 'OUT' if product.current_stock == 0 else 'LOW'
                low_stock_data.append([
                    product.name[:35],
                    f"{product.current_stock:.1f} {product.get_unit_display()}",
                    f"{product.low_stock_threshold:.1f} {product.get_unit_display()}",
                    status
                ])
            
            low_stock_table = Table(low_stock_data, colWidths=[180, 90, 90, 60])
            low_stock_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), self.warning_color),
                ('TEXTCOLOR', (0, 0), (-1, 0), white),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('ALIGN', (0, 1), (0, -1), 'LEFT'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 11),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [white, HexColor('#fef3c7')]),
            ]))
            
            # Color code status
            for i in range(1, len(low_stock_data)):
                if low_stock_data[i][3] == 'OUT':
                    low_stock_table.setStyle(TableStyle([
                        ('TEXTCOLOR', (3, i), (3, i), self.danger_color),
                        ('FONTNAME', (3, i), (3, i), 'Helvetica-Bold'),
                    ]))
            
            elements.append(low_stock_table)
        else:
            elements.append(Paragraph("✅ No products are currently low on stock!", self.styles['Normal']))
        
        elements.append(Spacer(1, 20))
        
        # Customer Analytics (if applicable)
        if data['customer_metrics']:
            elements.append(Paragraph("Top Customers", self.styles['SectionHeader']))
            
            customer_data = [['Rank', 'Customer Name', 'Orders', 'Total Spent']]
            for idx, customer in enumerate(data['customer_metrics'][:5], 1):
                customer_data.append([
                    str(idx),
                    customer['customer_name'][:30],
                    str(customer['purchase_count']),
                    f"₹{customer['total_spent']:,.2f}"
                ])
            
            customer_table = Table(customer_data, colWidths=[40, 200, 80, 120])
            customer_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), self.primary_color),
                ('TEXTCOLOR', (0, 0), (-1, 0), white),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('ALIGN', (1, 1), (1, -1), 'LEFT'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 11),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [white, HexColor('#f3f4f6')]),
            ]))
            elements.append(customer_table)
        
        # Footer
        elements.append(Spacer(1, 30))
        elements.append(Paragraph(
            "This report is system-generated and confidential. For internal use only.",
            self.styles['Footer']
        ))
        
        # Build PDF
        doc.build(elements)
        
        if response is None:
            buffer.seek(0)
            return buffer
        return response