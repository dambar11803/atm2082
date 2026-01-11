from django import forms
from .models import AtmCard


class AtmCardForm(forms.ModelForm):
    """
    Form for creating and updating ATM Card records
    """
    
    class Meta:
        model = AtmCard
        fields = [
            'client_name',
            'atm_card_no',
            'account_number',
            'card_status',
            'batch_no'
        ]
        
        widgets = {
            'client_name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Enter client full name'
            }),
            'atm_card_no': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': '1234567812345678',
                'maxlength': '16'
            }),
            'account_number': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Enter account number'
            }),
            'card_status': forms.Select(attrs={
                'class': 'form-control'
            }),
            'batch_no': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Enter batch number'
            }),
        }
        
        labels = {
            'client_name': 'Client Name *',
            'atm_card_no': 'ATM Card Number',
            'account_number': 'Account Number *',
            'card_status': 'Card Status',
            'batch_no': 'Batch Number *',
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Make atm_card_no and card_status optional
        self.fields['atm_card_no'].required = False
        self.fields['card_status'].required = False
    
    def clean_atm_card_no(self):
        """Validate ATM card number only if provided"""
        atm_card_no = self.cleaned_data.get('atm_card_no')
        
        # If field is empty, return empty string (it's optional now)
        if not atm_card_no:
            return ''
        
        # Remove any spaces or dashes
        atm_card_no = atm_card_no.replace(' ', '').replace('-', '')
        
        # Check if it's 16 digits
        if not atm_card_no.isdigit():
            raise forms.ValidationError('ATM card number must contain only digits')
        
        if len(atm_card_no) != 16:
            raise forms.ValidationError('ATM card number must be exactly 16 digits')
        
        # Check for duplicate (excluding current instance in update)
        queryset = AtmCard.objects.filter(atm_card_no=atm_card_no)
        if self.instance.pk:
            queryset = queryset.exclude(pk=self.instance.pk)
        
        if queryset.exists():
            raise forms.ValidationError('This ATM card number already exists in the system')
        
        return atm_card_no
    
    def clean_account_number(self):
        """Validate account number"""
        account_number = self.cleaned_data.get('account_number')
        
        # Remove any spaces or dashes
        account_number = account_number.replace(' ', '').replace('-', '')
        
        if not account_number.isdigit():
            raise forms.ValidationError('Account number must contain only digits')
        
        if len(account_number) < 10 or len(account_number) > 16:
            raise forms.ValidationError('Account number must be between 10 to 16 digits')
        
        return account_number
    
    def clean_client_name(self):
        """Validate and clean client name"""
        client_name = self.cleaned_data.get('client_name')
        
        # Remove extra spaces
        client_name = ' '.join(client_name.split())
        
        if len(client_name) < 3:
            raise forms.ValidationError('Client name must be at least 3 characters long')
        
        return client_name.title()


class CardSearchForm(forms.Form):
    """
    Form for searching ATM cards
    """
    search_query = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Search by client name, card number, or account number...'
        })
    )
    
    card_status = forms.ChoiceField(
        required=False,
        choices=[('', 'All Status')] + AtmCard.CARD_STATUS_CHOICES,
        widget=forms.Select(attrs={
            'class': 'form-control'
        })
    )
    
    batch_no = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Filter by batch number'
        })
    )


class BulkImportForm(forms.Form):
    """
    Form for bulk importing ATM cards from Excel file
    """
    excel_file = forms.FileField(
        label='Excel File',
        help_text='Upload an Excel file (.xlsx or .xls) with card details',
        widget=forms.FileInput(attrs={
            'class': 'form-control',
            'accept': '.xlsx,.xls'
        })
    )
    
    def clean_excel_file(self):
        excel_file = self.cleaned_data.get('excel_file')
        
        if excel_file:
            # Check file size (max 5MB)
            if excel_file.size > 5 * 1024 * 1024:
                raise forms.ValidationError('File size must not exceed 5MB')
            
            # Check file extension
            if not excel_file.name.endswith(('.xlsx', '.xls')):
                raise forms.ValidationError('Only Excel files (.xlsx, .xls) are allowed')
        
        return excel_file