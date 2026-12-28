from django.shortcuts import render, get_object_or_404, redirect
from django.views.decorators.http import require_GET, require_http_methods, require_POST
from django.contrib import messages

from .forms import TicketForm
from .models import Ticket, Counter

# Create your views here.
@require_GET
def home(request):
    return render(request, 'queues/home.html', {
    'counters': Counter.objects.all()
    })

@require_GET
def display(request):
    recent = list(Ticket.objects.called().select_related('counter').order_by('-called_at')[:6])

    return render(request, 'queues/display.html', {
        'current': recent[0] if recent else None,
        'history': recent[1:]
    })

@require_http_methods(['GET', 'POST'])
def kiosk(request):
    if request.method == 'POST':
        form = TicketForm(request.POST)
        if form.is_valid():
            ticket = Ticket.objects.create_next(form.cleaned_data['kind'])
            return redirect('queues:ticket_detail', ticket_id=ticket.id)
    else:
        form = TicketForm()

    return render(request, 'queues/kiosk.html', {
        'form': form,
        'kinds': Ticket.Kind.choices
    })

@require_GET
def ticket_detail(request, ticket_id):
    ticket = get_object_or_404(Ticket, pk=ticket_id)

    return render(request, 'queues/ticket_detail.html', {'ticket': ticket})

@require_GET
def counter_detail(request, counter_id):  
    counter = get_object_or_404(Counter, pk=counter_id)

    return render(request, 'queues/counter.html',{
        'counter': counter,
        'current': counter.current_ticket(),
        'waiting_count': Ticket.objects.waiting().count()
    })

@require_POST
def counter_call(request, counter_id):
    counter = get_object_or_404(Counter, pk=counter_id)
    ticket = counter.call_next()

    if ticket is None:
        if counter.is_open:
            messages.info(request, 'Não há senhas na fila.')
        else:
            messages.warning(request, 'entre no guichê antes de chamar senhas.')

    return redirect('queues:counter_detail', counter_id=counter.id)

@require_POST
def counter_join(request, counter_id):
    counter = get_object_or_404(Counter, pk=counter_id)
    counter.join()
    return redirect('queues:counter_detail', counter_id=counter.id)

@require_POST
def counter_leave(request, counter_id):
    counter = get_object_or_404(Counter, pk=counter_id)
    counter.leave()

    messages.info(request, f'{counter.name} fechado!')
    return redirect('queues:counter_detail', counter_id=counter.id)