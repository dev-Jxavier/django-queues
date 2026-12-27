from django.urls import path
from . import views

app_name = 'queues'

urlpatterns = [
    path('', views.home, name='home'),
    path('display/', views.display, name='display'),
    path('kiosk/', views.kiosk, name='kiosk'),
    path('kiosk/ticket/<int:ticket_id>/', views.ticket_detail, name='ticket_detail'),
    path('counter/<int:counter_id>/', views.counter_detail, name='counter_detail'),
]