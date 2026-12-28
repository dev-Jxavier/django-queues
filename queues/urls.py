from django.urls import path
from . import views

app_name = 'queues'

urlpatterns = [
    path('', views.home, name='home'),
    path('display/', views.display, name='display'),
    path('kiosk/', views.kiosk, name='kiosk'),
    path('kiosk/ticket/<int:ticket_id>/', views.ticket_detail, name='ticket_detail'),
    path('counter/<int:counter_id>/', views.counter_detail, name='counter_detail'),
    path('counter/<int:counter_id>/call/', views.counter_call, name='counter_call'),
    path('counter/<int:counter_id>/join/', views.counter_join, name='counter_join'),
    path('counter/<int:counter_id>/leave/', views.counter_leave, name='counter_leave'),
]