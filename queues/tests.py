from django.test import TestCase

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