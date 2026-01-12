from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
from django.db.models import Q, Count
from django.utils import timezone
from datetime import timedelta, datetime
import json
import openpyxl
from openpyxl import load_workbook
from io import BytesIO
from .models import AtmCard
from .forms import AtmCardForm, CardSearchForm, BulkImportForm



# Add these lines after the existing card status statistics in your dashboard function
# Location: Around line 33-37 in your views.py

def dashboard(request):
    """
    Main dashboard view with statistics and analytics
    """
    # Get current date/time
    now = timezone.now()
    today = now.date()
    
    # Calculate date ranges
    week_ago = today - timedelta(days=7)
    month_ago = today - timedelta(days=30)
    
    # Total statistics
    total_cards = AtmCard.objects.count()
    new_cards = AtmCard.objects.filter(card_status='new').count()
    reissued_cards = AtmCard.objects.filter(card_status='re-issue').count()
    repin_cards = AtmCard.objects.filter(card_status='re-pin').count()
    renew_cards = AtmCard.objects.filter(card_status='renew').count()
    
    # ============= ADD THESE LINES =============
    # Card action statistics
    not_acknowledged_cards = AtmCard.objects.filter(card_action='not_acknowledged').count()
    acknowledged_cards = AtmCard.objects.filter(card_action='acknowledged').count()
    delivered_cards = AtmCard.objects.filter(card_action='delivered').count()
    # ==========================================
    
    # Time-based statistics
    today_cards = AtmCard.objects.filter(created_date__date=today).count()
    week_cards = AtmCard.objects.filter(created_date__date__gte=week_ago).count()
    month_cards = AtmCard.objects.filter(created_date__date__gte=month_ago).count()
    new_this_month = AtmCard.objects.filter(
        created_date__date__gte=month_ago,
        card_status='new'
    ).count()
    
    # Calculate percentages
    new_percentage = round((new_cards / total_cards * 100), 1) if total_cards > 0 else 0
    reissued_percentage = round((reissued_cards / total_cards * 100), 1) if total_cards > 0 else 0
    repin_percentage = round((repin_cards / total_cards * 100), 1) if total_cards > 0 else 0
    renew_percentage = round((renew_cards / total_cards * 100), 1) if total_cards > 0 else 0
    
    # ============= ADD THESE LINES =============
    # Calculate card action percentages
    not_acknowledged_percentage = round((not_acknowledged_cards / total_cards * 100), 1) if total_cards > 0 else 0
    acknowledged_percentage = round((acknowledged_cards / total_cards * 100), 1) if total_cards > 0 else 0
    delivered_percentage = round((delivered_cards / total_cards * 100), 1) if total_cards > 0 else 0
    # ==========================================
    
    # Recent cards (last 5)
    recent_cards = AtmCard.objects.all().order_by('-created_date')[:5]
    
    # Batch statistics (top 5 batches)
    batch_stats = AtmCard.objects.values('batch_no').annotate(
        count=Count('id')
    ).order_by('-count')[:5]
    
    # Calculate batch percentages
    for batch in batch_stats:
        batch['percentage'] = round((batch['count'] / total_cards * 100), 1) if total_cards > 0 else 0
    
    # Monthly trend data (last 6 months)
    monthly_data = []
    monthly_labels = []
    
    for i in range(5, -1, -1):
        month_start = (now - timedelta(days=30*i)).replace(day=1)
        if i > 0:
            month_end = (now - timedelta(days=30*(i-1))).replace(day=1)
        else:
            month_end = now
        
        count = AtmCard.objects.filter(
            created_date__gte=month_start,
            created_date__lt=month_end
        ).count()
        
        monthly_data.append(count)
        monthly_labels.append(month_start.strftime('%b %Y'))
    
    # Prepare statistics dictionary
    stats = {
        'total_cards': total_cards,
        'new_cards': new_cards,
        'reissued_cards': reissued_cards,
        'repin_cards': repin_cards,
        'renew_cards': renew_cards,
        'new_percentage': new_percentage,
        'reissued_percentage': reissued_percentage,
        'repin_percentage': repin_percentage,
        'renew_percentage': renew_percentage,
        'today_cards': today_cards,
        'week_cards': week_cards,
        'month_cards': month_cards,
        'new_this_month': new_this_month,
        # ============= ADD THESE LINES =============
        'not_acknowledged_cards': not_acknowledged_cards,
        'acknowledged_cards': acknowledged_cards,
        'delivered_cards': delivered_cards,
        'not_acknowledged_percentage': not_acknowledged_percentage,
        'acknowledged_percentage': acknowledged_percentage,
        'delivered_percentage': delivered_percentage,
        # ==========================================
    }
    
    context = {
        'stats': stats,
        'recent_cards': recent_cards,
        'batch_stats': batch_stats,
        'monthly_data': json.dumps(monthly_data),
        'monthly_labels': json.dumps(monthly_labels),
        'today': today,
        'now': now,
    }
    
    return render(request, 'atm_management/dashboard.html', context)



def add_new_card(request):
    """
    View function to add a new ATM card record
    """
    if request.method == 'POST':
        form = AtmCardForm(request.POST)
        if form.is_valid():
            try:
                card = form.save()
                messages.success(
                    request, 
                    f'ATM card for {card.client_name} has been successfully created!'
                )
                return redirect('card_detail', pk=card.pk)
            except Exception as e:
                messages.error(request, f'Error creating card: {str(e)}')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = AtmCardForm()
    
    context = {
        'form': form,
        'title': 'Add New ATM Card',
        'button_text': 'Create Card'
    }
    return render(request, 'atm_management/card_form.html', context)



def card_list(request):
    """
    View function to display list of all ATM cards with search and filter functionality
    """
    # Get all cards
    cards = AtmCard.objects.all()
    
    # Initialize search form
    search_form = CardSearchForm(request.GET)
    
    # Apply filters if form is valid
    if search_form.is_valid():
        search_query = search_form.cleaned_data.get('search_query')
        card_status = search_form.cleaned_data.get('card_status')
        batch_no = search_form.cleaned_data.get('batch_no')
        
        # Search by client name, card number, or account number
        if search_query:
            cards = cards.filter(
                Q(client_name__icontains=search_query) |
                Q(atm_card_no__icontains=search_query) |
                Q(account_number__icontains=search_query)
            )
        
        # Filter by card status
        if card_status:
            cards = cards.filter(card_status=card_status)
        
        # Filter by batch number
        if batch_no:
            cards = cards.filter(batch_no__icontains=batch_no)
    
    # Pagination
    paginator = Paginator(cards, 100)  # Show 15 cards per page
    page = request.GET.get('page')
    
    try:
        cards_page = paginator.page(page)
    except PageNotAnInteger:
        # If page is not an integer, deliver first page
        cards_page = paginator.page(1)
    except EmptyPage:
        # If page is out of range, deliver last page
        cards_page = paginator.page(paginator.num_pages)
    
    # Statistics
    total_cards = AtmCard.objects.count()
    new_cards = AtmCard.objects.filter(card_status='new').count()
    reissued_cards = AtmCard.objects.filter(card_status='re-issue').count()
    
    context = {
        'cards': cards_page,
        'search_form': search_form,
        'title': 'ATM Card List',
        'total_cards': total_cards,
        'new_cards': new_cards,
        'reissued_cards': reissued_cards,
    }
    return render(request, 'atm_management/card_list.html', context)



def card_detail(request, pk):
    """
    View function to display detailed information about a specific ATM card
    """
    card = get_object_or_404(AtmCard, pk=pk)
    
    context = {
        'card': card,
        'title': f'Card Details - {card.client_name}'
    }
    return render(request, 'atm_management/card_detail.html', context)



def edit_card(request, pk):
    """
    View function to edit an existing ATM card record
    """
    card = get_object_or_404(AtmCard, pk=pk)
    
    if request.method == 'POST':
        form = AtmCardForm(request.POST, instance=card)
        if form.is_valid():
            try:
                card = form.save()
                messages.success(
                    request,
                    f'ATM card for {card.client_name} has been successfully updated!'
                )
                return redirect('card_detail', pk=card.pk)
            except Exception as e:
                messages.error(request, f'Error updating card: {str(e)}')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = AtmCardForm(instance=card)
    
    context = {
        'form': form,
        'card': card,
        'title': f'Edit Card - {card.client_name}',
        'button_text': 'Update Card'
    }
    return render(request, 'atm_management/card_form.html', context)



def delete_card(request, pk):
    """
    View function to delete an ATM card record
    """
    card = get_object_or_404(AtmCard, pk=pk)
    
    if request.method == 'POST':
        client_name = card.client_name
        try:
            card.delete()
            messages.success(request, f'ATM card for {client_name} has been deleted.')
            return redirect('card_list')
        except Exception as e:
            messages.error(request, f'Error deleting card: {str(e)}')
            return redirect('card_detail', pk=pk)
    
    context = {
        'card': card,
        'title': f'Delete Card - {card.client_name}'
    }
    return render(request, 'atm_management/card_confirm_delete.html', context)



def acknowledge_card(request, pk):
    """
    View function to mark a card as acknowledged
    Sets card_action to 'acknowledged'
    Users can acknowledge at any time (even if already acknowledged or delivered)
    """
    card = get_object_or_404(AtmCard, pk=pk)
    
    if card.card_action == 'not_acknowledged':
        card.card_action = 'acknowledged'
        card.save()
        messages.success(
            request,
            f'ATM card for <strong>{card.client_name}</strong> (Card: {card.get_masked_card_number()}) has been acknowledged successfully.',
        )
    elif card.card_action == 'acknowledged':
        messages.info(
            request,
            f'ATM card for <strong>{card.client_name}</strong> is already acknowledged.',
        )
    elif card.card_action == 'delivered':
        messages.info(
            request,
            f'ATM card for <strong>{card.client_name}</strong> has already been delivered on {card.card_delivered_date.strftime("%B %d, %Y") if card.card_delivered_date else "N/A"}.',
        )
    
    return redirect('card_list')


def deliver_card(request, pk):
    """
    View function to mark a card as delivered
    Sets card_action to 'delivered', card_delivered to True and card_delivered_date to current date
    Users can deliver directly without requiring acknowledgment first
    """
    card = get_object_or_404(AtmCard, pk=pk)
    
    if card.card_action == 'delivered':
        # Already delivered
        messages.info(
            request,
            f'ATM card for {card.client_name} was already delivered on {card.card_delivered_date.strftime("%B %d, %Y") if card.card_delivered_date else "N/A"}.',
        )
    else:
        # Deliver the card (whether acknowledged or not)
        card.card_action = 'delivered'
        card.card_delivered = True
        card.card_delivered_date = timezone.now().date()
        card.save()
        messages.success(
            request,
            f'ATM card for {card.client_name} has been delivered successfully.',
        )
    
    return redirect('card_list')


# ========================================================================
# UPDATED FUNCTION: import_cards (with UNIQUE atm_card_no generation)
# ========================================================================

def import_cards(request):
    """
    View function to import bulk ATM cards from Excel file
    Expected columns: Client Name, Account Number, Card Status, Batch No, Card Action
    NOTE: ATM Card Number is automatically generated as unique value
    """
    if request.method == 'POST':
        form = BulkImportForm(request.POST, request.FILES)
        if form.is_valid():
            excel_file = request.FILES['excel_file']
            
            # Validate file extension
            if not excel_file.name.endswith(('.xlsx', '.xls')):
                messages.error(request, 'Invalid file format. Please upload an Excel file (.xlsx or .xls)')
                return redirect('import_cards')
            
            try:
                from openpyxl import load_workbook
                import uuid
                
                # Load the workbook
                wb = load_workbook(excel_file)
                ws = wb.active
                
                # Statistics
                success_count = 0
                error_count = 0
                errors = []
                
                # Skip header row and process data
                for row_num, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
                    try:
                        # Extract data from Excel columns
                        # Expected columns: Client Name, Account Number, Card Status, Batch No, Card Action
                        client_name = str(row[0]).strip() if row[0] else None
                        account_number = str(row[1]).strip() if row[1] else None
                        card_status = str(row[2]).strip().lower() if row[2] else 'new'
                        batch_no = str(row[3]).strip() if row[3] else None
                        card_action = str(row[4]).strip().lower().replace(' ', '_') if row[4] else 'not_acknowledged'
                        
                        # Validate required fields
                        if not all([client_name, account_number, batch_no]):
                            errors.append(f'Row {row_num}: Missing required fields (Client Name, Account Number, or Batch Number)')
                            error_count += 1
                            continue
                        
                        # Clean account number (remove spaces and dashes only)
                        account_number = account_number.replace(' ', '').replace('-', '')
                        
                        # Validate card status
                        valid_statuses = ['new', 're-issue', 're-pin', 'renew']
                        if card_status not in valid_statuses:
                            card_status = 'new'  # Default to new if invalid
                        
                        # Validate Card Action
                        # Handle different input formats
                        card_action_map = {
                            'not_acknowledged': 'not_acknowledged',
                            'notacknowledged': 'not_acknowledged',
                            'not acknowledged': 'not_acknowledged',
                            'acknowledged': 'acknowledged',
                            'acknowledge': 'acknowledged',
                            'delivered': 'delivered',
                            'deliver': 'delivered',
                        }
                        
                        card_action = card_action_map.get(card_action.replace(' ', '_'), 'not_acknowledged')
                        
                        valid_actions = ['not_acknowledged', 'acknowledged', 'delivered']
                        if card_action not in valid_actions:
                            card_action = 'not_acknowledged'  # Default to not_acknowledged if invalid
                        
                        # ============= SOLUTION: Generate unique ATM card number =============
                        # Option 1: Use the account number as the card number (if unique)
                        # atm_card_no = account_number
                        
                        # Option 2: Generate a unique placeholder using row number
                        # atm_card_no = f"TEMP{str(row_num).zfill(10)}"  # e.g., TEMP0000000002
                        
                        # Option 3: Generate random 16-digit number (RECOMMENDED)
                        import random
                        atm_card_no = ''.join([str(random.randint(0, 9)) for _ in range(16)])
                        
                        # Check if this random number already exists, if so, regenerate
                        while AtmCard.objects.filter(atm_card_no=atm_card_no).exists():
                            atm_card_no = ''.join([str(random.randint(0, 9)) for _ in range(16)])
                        # =====================================================================
                        
                        # Create the card
                        # Set card_delivered and card_delivered_date based on card_action
                        card_delivered = True if card_action == 'delivered' else False
                        card_delivered_date = timezone.now().date() if card_action == 'delivered' else None
                        
                        AtmCard.objects.create(
                            client_name=client_name.title(),
                            atm_card_no=atm_card_no,  # Now unique for each record
                            account_number=account_number,
                            card_status=card_status,
                            batch_no=batch_no,
                            card_action=card_action,
                            card_delivered=card_delivered,
                            card_delivered_date=card_delivered_date
                        )
                        
                        success_count += 1
                        
                    except Exception as e:
                        errors.append(f'Row {row_num}: {str(e)}')
                        error_count += 1
                
                # Display results
                if success_count > 0:
                    messages.success(request, f'Successfully imported {success_count} card(s)')
                
                if error_count > 0:
                    error_message = f'{error_count} card(s) failed to import:<br>'
                    error_message += '<br>'.join(errors[:10])  # Show first 10 errors
                    if len(errors) > 10:
                        error_message += f'<br>...and {len(errors) - 10} more errors'
                    messages.error(request, error_message)
                
                if success_count > 0:
                    return redirect('card_list')
                    
            except Exception as e:
                messages.error(request, f'Error processing Excel file: {str(e)}')
                return redirect('import_cards')
    else:
        form = BulkImportForm()
    
    context = {
        'form': form,
        'title': 'Import Cards from Excel'
    }
    return render(request, 'atm_management/import_cards.html', context)


# ========================================================================
# ALTERNATIVE SOLUTIONS (Choose one based on your preference)
# ========================================================================

"""
SOLUTION OPTIONS for generating unique ATM Card Numbers:

1. USE ACCOUNT NUMBER (if unique in your system):
   atm_card_no = account_number
   
2. USE ROW-BASED PLACEHOLDER:
   atm_card_no = f"TEMP{str(row_num).zfill(10)}"
   Result: TEMP0000000002, TEMP0000000003, etc.
   
3. USE RANDOM 16-DIGIT NUMBER (RECOMMENDED - shown above):
   atm_card_no = ''.join([str(random.randint(0, 9)) for _ in range(16)])
   Result: 1234567890123456, 9876543210987654, etc.
   
4. USE UUID-BASED (if you want to store non-numeric):
   atm_card_no = str(uuid.uuid4())[:16].replace('-', '0')
   
5. USE SEQUENTIAL AUTO-INCREMENT:
   # Get the last card number and increment
   last_card = AtmCard.objects.order_by('-id').first()
   if last_card and last_card.atm_card_no.isdigit():
       next_num = int(last_card.atm_card_no) + 1
       atm_card_no = str(next_num).zfill(16)
   else:
       atm_card_no = '0000000000000001'

RECOMMENDATION:
- Use Option 3 (Random 16-digit) for production
- Easy to update later with real card numbers
- Looks like real card numbers
- Unique and random
"""


# ========================================================================
# NO CHANGES NEEDED for download_template
# ========================================================================

def download_template(request):
    """
    View function to download Excel template for bulk import
    Template has 5 columns (ATM Card Number removed)
    """
    from django.http import HttpResponse
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment
    from io import BytesIO
    
    # Create a new workbook
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "ATM Cards Template"
    
    # Define headers WITHOUT ATM Card Number
    headers = ['Client Name', 'Account Number', 'Card Status', 'Batch Number', 'Card Action']
    ws.append(headers)
    
    # Add sample data WITHOUT ATM Card Number
    sample_data = [
        ['John Doe', '1234567890', 'new', 'BATCH001', 'Not Acknowledged'],
        ['Jane Smith', '9876543210', 're-issue', 'BATCH001', 'Acknowledged'],
        ['Bob Johnson', '1122334455', 're-pin', 'BATCH002', 'Delivered'],
        ['Alice Williams', '5566778899', 'renew', 'BATCH003', 'Not Acknowledged'],
    ]
    
    for row in sample_data:
        ws.append(row)
    
    # Style the header row
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
    header_alignment = Alignment(horizontal="center", vertical="center")
    
    for cell in ws[1]:
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_alignment
    
    # Adjust column widths (5 columns only)
    ws.column_dimensions['A'].width = 20  # Client Name
    ws.column_dimensions['B'].width = 18  # Account Number
    ws.column_dimensions['C'].width = 15  # Card Status
    ws.column_dimensions['D'].width = 15  # Batch Number
    ws.column_dimensions['E'].width = 18  # Card Action
    
    # Save to BytesIO
    output = BytesIO()
    wb.save(output)
    output.seek(0)
    
    # Create HTTP response
    response = HttpResponse(
        output.read(),
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = 'attachment; filename=atm_cards_template.xlsx'
    
    return response


# ========================================================================
# MAKE SURE TO ADD THIS IMPORT AT THE TOP OF views.py
# ========================================================================
"""
Add this to the top of your views.py file:

import random
"""