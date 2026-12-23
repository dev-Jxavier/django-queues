from django.urls import path
from . import views

app_name = 'queues'

urlpatterns = [
    path('', views.home, name='home'),
    path('display/', views.display, name='display'),
    path('kiosk/', views.kiosk, name='kiosk'),
    path('counter/<int:counter_id>/', views.counter_detail, name='counter'),
]