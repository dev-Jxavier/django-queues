from django import forms
from .models import Ticket

class TicketForm(forms.Form):
    kind = forms.ChoiceField(choices=Ticket.Kind.choices)