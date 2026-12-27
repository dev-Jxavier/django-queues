from django.contrib import admin
from .models import Ticket, Counter

# Register your models here.
@admin.register(Counter)
class counterAdmin(admin.ModelAdmin):
    list_display = ['name', 'is_open']
    list_editable = ['is_open']

@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = ['code', 'kind', 'created_at', 'status', 'counter', 'called_at']
    list_filter = ['kind', 'issued_on', 'status', 'counter']
    readonly_fields = ['issued_on','created_at']