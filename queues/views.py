from django.shortcuts import render, get_object_or_404, redirect
from django.views.decorators.http import require_GET, require_http_methods

from .forms import TicketForm
from .models import Ticket, Counter

# Create your views here.
@require_GET
def home(request):
    return render(request, 'queues/home.html', {
    'counters': Counter.objects.all()
    })

def display(request):
    return render(request, 'queues/display.html')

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


def counter_detail(request, counter_id):  
    return render(request, 'queues/counter.html')