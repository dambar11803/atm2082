from django.db import models
from django.core.validators import RegexValidator


class AtmCard(models.Model):
    """
    Model to store and manage ATM card records in a banking branch
    """
    
    # Card Status Choices
    CARD_STATUS_CHOICES = [
        ('new', 'New'),
        ('re-issue', 'Re-Issue'),
        ('re-pin', 'Re-PIN'),
        ('renew', 'Renew'),
    ]
    
    CARD_ACTION_CHOICES = [
        ('not_acknowledged', 'Not_Acknowledged'),
        ('acknowledged', 'Acknowledged'),
        ('delivered', 'Delivered'),
        
    ]
    
    # Validators
    atm_card_validator = RegexValidator(
        regex=r'^\d{16}$',
        message='ATM card number must be exactly 16 digits'
    )
    
    account_number_validator = RegexValidator(
        regex=r'^\d{10,16}$',
        message='Account number must be between 10 to 16 digits'
    )
    
    # Fields
    client_name = models.CharField(
        max_length=200,
        verbose_name='Client Name',
        help_text='Full name of the card holder'
    )
    
    atm_card_no = models.CharField(
        max_length=16,
        unique=True,
        validators=[atm_card_validator],
        verbose_name='ATM Card Number',
        help_text='16-digit ATM card number'
    )
    
    account_number = models.CharField(
        max_length=16,
        validators=[account_number_validator],
        verbose_name='Account Number',
        help_text='Bank account number'
    )
    
    card_status = models.CharField(
        max_length=20,
        choices=CARD_STATUS_CHOICES,
        default='new',
        verbose_name='Card Status'
    )
    
    card_action = models.CharField(
        max_length=20,
        choices=CARD_ACTION_CHOICES,
        default='not_acknowledged',
        verbose_name='Card Action Status'
    )
    
    created_date = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Created Date'
    )
    
    card_delivered = models.BooleanField(
        default=False,
        verbose_name='Card Delivered',
        help_text='Whether the card has been Delivered to the client'
    )
    
    card_delivered_date = models.DateField(
        null=True,
        blank=True,
        verbose_name='Card Delivered Date',
        help_text='Date when the card was delivered to the client'
    )
    
    batch_no = models.CharField(
        max_length=50,
        verbose_name='Batch Number',
        help_text='Batch number for card processing'
    )
    
    # Additional useful fields
    updated_date = models.DateTimeField(
        auto_now=True,
        verbose_name='Last Updated'
    )
    
    class Meta:
        verbose_name = 'ATM Card'
        verbose_name_plural = 'ATM Cards'
        ordering = ['-created_date']
        indexes = [
            models.Index(fields=['atm_card_no']),
            models.Index(fields=['account_number']),
            models.Index(fields=['card_status']),
        ]
    
    def __str__(self):
        return f"{self.client_name} - {self.atm_card_no}"
    
    def get_masked_card_number(self):
        """Returns masked card number (e.g., **** **** **** 1234)"""
        if len(self.atm_card_no) == 16:
            return f"**** **** **** {self.atm_card_no[-4:]}"
        return self.atm_card_no
    
    def get_card_status_display_color(self):
        """Returns color code for card status display"""
        status_colors = {
            'new': 'green',
            're-issue': 'blue',
            're-pin': 'orange',
            'renew': 'purple',
        }
        return status_colors.get(self.card_status, 'gray')