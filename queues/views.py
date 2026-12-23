from django.shortcuts import render

# Create your views here.
def home(request):
    return render(request, 'queues/home.html')

def display(request):
    return render(request, 'queues/display.html')

def kiosk(request):
    return render(request, 'queues/kiosk.html')

def counter_detail(request, counter_id):  
    return render(request, 'queues/counter.html')