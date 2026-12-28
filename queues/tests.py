from django.test import TestCase
from django.urls import reverse

from .models import Ticket, Counter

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
    def test_display_shows_current_and_at_most_five_in_history(self):
        counter = Counter.objects.create(name='Guichê 1', is_open=True)
        for _ in range(8):
            Ticket.objects.create_next(Ticket.Kind.NORMAL)
        for _ in range(8):
            counter.call_next()

        response = self.client.get(reverse('queues:display'))

        self.assertEqual(response.context['current'].code, 'N008')
        self.assertEqual(len(response.context['history']), 5)


    def test_counter_actions_only_accept_post(self):
        counter = Counter.objects.create(name='Guichê 1', is_open=True)

        response = self.client.get(reverse('queues:counter_call', args=[counter.id]))

        self.assertEqual(response.status_code, 405)
    
    def test_kiosk_post_creates_ticket_and_redirects(self):
        response = self.client.post(reverse('queues:kiosk'), {'kind': 'P'})

        ticket = Ticket.objects.get()
        self.assertEqual(ticket.code, 'P001')
        self.assertRedirects(response, reverse('queues:ticket_detail', args=[ticket.id]))

    def test_kiosk_rejects_invalid_kind(self):
        response = self.client.post(reverse('queues:kiosk'), {'kind': 'X'})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Ticket.objects.count(), 0)

class CounterRulesTests(TestCase):
    def setUp(self):
        self.counter = Counter.objects.create(name='Guichê 1', is_open=True)

    def test_preferred_is_called_first_even_if_it_arrived_later(self):
        Ticket.objects.create_next(Ticket.Kind.NORMAL)
        preferred = Ticket.objects.create_next(Ticket.Kind.PREFERRED)

        self.assertEqual(self.counter.call_next(), preferred)

    def test_calling_next_finishes_the_previous_ticket(self):
        first = Ticket.objects.create_next(Ticket.Kind.NORMAL)
        Ticket.objects.create_next(Ticket.Kind.NORMAL)

        self.counter.call_next()
        self.counter.call_next()

        first.refresh_from_db()
        self.assertEqual(first.status, Ticket.Status.SERVED)

    def test_empty_queue_returns_none(self):
        self.assertIsNone(self.counter.call_next())

    def test_closed_counter_does_not_call(self):
        self.counter.leave()
        Ticket.objects.create_next(Ticket.Kind.NORMAL)

        self.assertIsNone(self.counter.call_next())
        self.assertEqual(Ticket.objects.waiting().count(), 1)

    def test_leave_finishes_current_ticket_and_closes(self):
        Ticket.objects.create_next(Ticket.Kind.NORMAL)
        ticket = self.counter.call_next()

        self.counter.leave()

        ticket.refresh_from_db()
        self.counter.refresh_from_db()
        self.assertEqual(ticket.status, Ticket.Status.SERVED)
        self.assertFalse(self.counter.is_open)