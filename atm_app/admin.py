from django.contrib import admin
from django.utils.html import format_html
from .models import AtmCard


@admin.register(AtmCard)
class AtmCardAdmin(admin.ModelAdmin):
    """
    Admin interface for ATM Card management
    """
    
    list_display = [
        'client_name',
        'masked_card_number',
        'account_number',
        'status_badge',
        'action_badge',  # Added action badge
        'delivered_status',  # Added delivered status
        'card_delivered_date',
        'batch_no',
        'created_date'
    ]
    
    list_filter = [
        'card_status',
        'card_action',  # Added filter for card_action
        'card_delivered',  # Added filter for delivered status
        'card_delivered_date',
        'created_date',
        'batch_no'
    ]
    
    search_fields = [
        'client_name',
        'atm_card_no',
        'account_number',
        'batch_no'
    ]
    
    readonly_fields = [
        'created_date',
        'updated_date',
        'masked_card_number'
    ]
    
    fieldsets = (
        ('Client Information', {
            'fields': ('client_name', 'account_number')
        }),
        ('Card Details', {
            'fields': (
                'atm_card_no', 
                'masked_card_number', 
                'card_status', 
                'batch_no'
            )
        }),
        ('Card Action & Delivery', {  # New section
            'fields': (
                'card_action',
                'card_delivered',
                'card_delivered_date'
            ),
            'description': 'Manage card acknowledgment and delivery status'
        }),
        ('System Information', {
            'fields': ('created_date', 'updated_date'),
            'classes': ('collapse',)
        }),
    )
    
    list_per_page = 25
    date_hierarchy = 'created_date'
    
    actions = [
        'mark_as_reissue', 
        'mark_as_renew',
        'mark_as_acknowledged',  # New action
        'mark_as_delivered'  # New action
    ]
    
    def masked_card_number(self, obj):
        """Display masked card number for security"""
        return obj.get_masked_card_number()
    masked_card_number.short_description = 'Card Number'
    
    def status_badge(self, obj):
        """Display card status with colored badge"""
        color = obj.get_card_status_display_color()
        return format_html(
            '<span style="background-color: {}; color: white; padding: 3px 10px; '
            'border-radius: 3px; font-weight: bold;">{}</span>',
            color,
            obj.get_card_status_display()
        )
    status_badge.short_description = 'Card Status'
    
    def action_badge(self, obj):
        """Display card action status with colored badge"""
        colors = {
            'not_acknowledged': '#6c757d',  # Gray
            'acknowledged': '#ffc107',  # Yellow/Warning
            'delivered': '#28a745',  # Green
        }
        color = colors.get(obj.card_action, '#6c757d')
        
        return format_html(
            '<span style="background-color: {}; color: white; padding: 3px 10px; '
            'border-radius: 3px; font-weight: bold;">{}</span>',
            color,
            obj.get_card_action_display()
        )
    action_badge.short_description = 'Action Status'
    
    def delivered_status(self, obj):
        """Display delivery status with icon"""
        if obj.card_delivered:
            return format_html(
                '<span style="color: green;">✓ Delivered</span>'
            )
        return format_html(
            '<span style="color: gray;">✗ Not Delivered</span>'
        )
    delivered_status.short_description = 'Delivered'
    
    def mark_as_reissue(self, request, queryset):
        """Bulk action to mark cards as re-issue"""
        updated = queryset.update(card_status='re-issue')
        self.message_user(request, f'{updated} card(s) marked as re-issue.')
    mark_as_reissue.short_description = 'Mark selected as Re-Issue'
    
    def mark_as_renew(self, request, queryset):
        """Bulk action to mark cards as renew"""
        updated = queryset.update(card_status='renew')
        self.message_user(request, f'{updated} card(s) marked as renew.')
    mark_as_renew.short_description = 'Mark selected as Renew'
    
    def mark_as_acknowledged(self, request, queryset):
        """Bulk action to mark cards as acknowledged"""
        updated = queryset.filter(card_action='not_acknowledged').update(card_action='acknowledged')
        self.message_user(request, f'{updated} card(s) marked as acknowledged.')
    mark_as_acknowledged.short_description = 'Mark selected as Acknowledged'
    
    def mark_as_delivered(self, request, queryset):
        """Bulk action to mark cards as delivered"""
        from django.utils import timezone
        updated_count = 0
        for card in queryset.filter(card_action='acknowledged'):
            card.card_action = 'delivered'
            card.card_delivered = True
            card.card_delivered_date = timezone.now().date()
            card.save()
            updated_count += 1
        self.message_user(request, f'{updated_count} card(s) marked as delivered.')
    mark_as_delivered.short_description = 'Mark selected as Delivered'
    
    def get_queryset(self, request):
        """Optimize queries"""
        qs = super().get_queryset(request)
        return qs.select_related()
    
    def has_delete_permission(self, request, obj=None):
        """Restrict delete permission to superusers only"""
        return request.user.is_superuser