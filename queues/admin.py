from django.contrib import admin

# Register your models here.
from .models import Ticket

@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = ['code', 'kind', 'created_at']
    list_filter = ['kind']
    readonly_fields = ['created_at']