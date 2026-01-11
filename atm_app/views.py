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


def import_cards(request):
    """
    View function to import bulk ATM cards from Excel file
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
                        # Expected columns: Client Name, ATM Card No, Account Number, Card Status, Batch No
                        client_name = str(row[0]).strip() if row[0] else None
                        atm_card_no = str(row[1]).strip() if row[1] else None
                        account_number = str(row[2]).strip() if row[2] else None
                        card_status = str(row[3]).strip().lower() if row[3] else 'new'
                        batch_no = str(row[4]).strip() if row[4] else None
                        
                        # Validate required fields
                        if not all([client_name, atm_card_no, account_number, batch_no]):
                            errors.append(f'Row {row_num}: Missing required fields')
                            error_count += 1
                            continue
                        
                        # Clean card number (remove spaces and dashes)
                        atm_card_no = atm_card_no.replace(' ', '').replace('-', '')
                        account_number = account_number.replace(' ', '').replace('-', '')
                        
                        # Validate card number length
                        if len(atm_card_no) != 16 or not atm_card_no.isdigit():
                            errors.append(f'Row {row_num}: Invalid ATM card number (must be 16 digits)')
                            error_count += 1
                            continue
                        
                        # Validate account number length
                        if len(account_number) < 10 or len(account_number) > 16 or not account_number.isdigit():
                            errors.append(f'Row {row_num}: Invalid account number (must be 10-16 digits)')
                            error_count += 1
                            continue
                        
                        # Validate card status
                        valid_statuses = ['new', 're-issue', 're-pin', 'renew']
                        if card_status not in valid_statuses:
                            card_status = 'new'  # Default to new if invalid
                        
                        # Check for duplicate card number
                        if AtmCard.objects.filter(atm_card_no=atm_card_no).exists():
                            errors.append(f'Row {row_num}: Card number {atm_card_no} already exists')
                            error_count += 1
                            continue
                        
                        # Create the card record
                        AtmCard.objects.create(
                            client_name=client_name.title(),
                            atm_card_no=atm_card_no,
                            account_number=account_number,
                            card_status=card_status,
                            batch_no=batch_no
                        )
                        
                        success_count += 1
                        
                    except Exception as e:
                        errors.append(f'Row {row_num}: {str(e)}')
                        error_count += 1
                        continue
                
                # Display results
                if success_count > 0:
                    messages.success(request, f'Successfully imported {success_count} card(s)!')
                
                if error_count > 0:
                    messages.warning(request, f'Failed to import {error_count} card(s). Check errors below.')
                    for error in errors[:10]:  # Show first 10 errors
                        messages.error(request, error)
                    if len(errors) > 10:
                        messages.info(request, f'... and {len(errors) - 10} more errors')
                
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



def download_template(request):
    """
    View function to download Excel template for bulk import
    """
    from django.http import HttpResponse
    
    # Create a new workbook
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "ATM Cards Template"
    
    # Define headers
    headers = ['Client Name', 'ATM Card Number', 'Account Number', 'Card Status', 'Batch Number']
    ws.append(headers)
    
    # Add sample data
    sample_data = [
        ['John Doe', '1234567812345678', '1234567890', 'new', 'BATCH001'],
        ['Jane Smith', '8765432187654321', '9876543210', 're-issue', 'BATCH001'],
        ['Bob Johnson', '1111222233334444', '1122334455', 're-pin', 'BATCH002'],
    ]
    
    for row in sample_data:
        ws.append(row)
    
    # Style the header row
    from openpyxl.styles import Font, PatternFill, Alignment
    
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
    header_alignment = Alignment(horizontal="center", vertical="center")
    
    for cell in ws[1]:
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_alignment
    
    # Adjust column widths
    ws.column_dimensions['A'].width = 20
    ws.column_dimensions['B'].width = 20
    ws.column_dimensions['C'].width = 18
    ws.column_dimensions['D'].width = 15
    ws.column_dimensions['E'].width = 15
    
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


# Copy and paste these functions to the END of your views.py file
# Location: D:\Django2082\ATM2082\atm\atm_app\views.py

# ========================================================================
# FUNCTION 1: import_cards
# ========================================================================


def import_cards(request):
    """
    View function to import bulk ATM cards from Excel file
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
                        # Expected columns: Client Name, ATM Card No, Account Number, Card Status, Batch No
                        client_name = str(row[0]).strip() if row[0] else None
                        atm_card_no = str(row[1]).strip() if row[1] else None
                        account_number = str(row[2]).strip() if row[2] else None
                        card_status = str(row[3]).strip().lower() if row[3] else 'new'
                        batch_no = str(row[4]).strip() if row[4] else None
                        
                        # Validate required fields
                        if not all([client_name, atm_card_no, account_number, batch_no]):
                            errors.append(f'Row {row_num}: Missing required fields')
                            error_count += 1
                            continue
                        
                        # Clean card number (remove spaces and dashes)
                        atm_card_no = atm_card_no.replace(' ', '').replace('-', '')
                        account_number = account_number.replace(' ', '').replace('-', '')
                        
                        # Validate card number length
                        if len(atm_card_no) != 16 or not atm_card_no.isdigit():
                            errors.append(f'Row {row_num}: Invalid ATM card number (must be 16 digits)')
                            error_count += 1
                            continue
                        
                        # Validate account number length
                        if len(account_number) < 10 or len(account_number) > 16 or not account_number.isdigit():
                            errors.append(f'Row {row_num}: Invalid account number (must be 10-16 digits)')
                            error_count += 1
                            continue
                        
                        # Validate card status
                        valid_statuses = ['new', 're-issue', 're-pin', 'renew']
                        if card_status not in valid_statuses:
                            errors.append(f'Row {row_num}: Invalid card status (must be one of: {", ".join(valid_statuses)})')
                            error_count += 1
                            continue
                        
                        # Check for duplicate card number
                        if AtmCard.objects.filter(atm_card_no=atm_card_no).exists():
                            errors.append(f'Row {row_num}: Card number {atm_card_no} already exists')
                            error_count += 1
                            continue
                        
                        # Create the card
                        AtmCard.objects.create(
                            client_name=client_name.title(),
                            atm_card_no=atm_card_no,
                            account_number=account_number,
                            card_status=card_status,
                            batch_no=batch_no,
                            card_delivered=False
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
# FUNCTION 2: download_template
# ========================================================================

def download_template(request):
    """
    View function to download Excel template for bulk import
    """
    from django.http import HttpResponse
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment
    from io import BytesIO
    
    # Create a new workbook
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "ATM Cards Template"
    
    # Define headers
    headers = ['Client Name', 'ATM Card Number', 'Account Number', 'Card Status', 'Batch Number']
    ws.append(headers)
    
    # Add sample data (3 example rows)
    sample_data = [
        ['John Doe', '1234567812345678', '1234567890', 'new', 'BATCH001'],
        ['Jane Smith', '8765432187654321', '9876543210', 're-issue', 'BATCH001'],
        ['Bob Johnson', '1111222233334444', '1122334455', 're-pin', 'BATCH002'],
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
    
    # Adjust column widths
    ws.column_dimensions['A'].width = 20
    ws.column_dimensions['B'].width = 20
    ws.column_dimensions['C'].width = 18
    ws.column_dimensions['D'].width = 15
    ws.column_dimensions['E'].width = 15
    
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
# ALSO ADD THESE IMPORTS AT THE TOP OF YOUR views.py FILE
# ========================================================================
"""
Make sure these imports are at the top of your views.py:

from django.http import HttpResponse
from io import BytesIO
import openpyxl
from openpyxl import load_workbook
from openpyxl.styles import Font, PatternFill, Alignment
"""