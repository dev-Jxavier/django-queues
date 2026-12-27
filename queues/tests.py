from django.test import TestCase
from django.urls import reverse

from .models import Ticket

# Create your tests here.
class TicketNumberingTests(TestCase):
    def test_each_kind_has_its_own_sequence(self):
        codes = [
            Ticket.objects.create_next(Ticket.Kind.NORMAL).code,
            Ticket.objects.create_next(Ticket.Kind.NORMAL).code,
            Ticket.objects.create_next(Ticket.Kind.PREFERRED).code,
        ]
        self.assertEqual(codes, ['N001', 'N002', 'P001'])

class ViewTests(TestCase):
    def test_kiosk_post_creates_ticket_and_redirects(self):
        response = self.client.post(reverse('queues:kiosk'), {'kind': 'P'})

        ticket = Ticket.objects.get()
        self.assertEqual(ticket.code, 'P001')
        self.assertRedirects(response, reverse('queues:ticket_detail', args=[ticket.id]))

    def test_kiosk_rejects_invalid_kind(self):
        response = self.client.post(reverse('queues:kiosk'), {'kind': 'X'})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Ticket.objects.count(), 0)