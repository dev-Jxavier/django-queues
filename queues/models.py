from django.db import models, IntegrityError, transaction
from django.db.models import Max
from django.utils import timezone

# Create your models here.
class TicketManager(models.Manager):
    def create_next(self, kind):
        today = timezone.localdate()
        for attempt in range(3):
                last = self.filter(kind=kind, issued_on=today).aggregate(last=Max('number'))['last'] or 0
                try:
                    with transaction.atomic():
                        return self.create(kind=kind, number=last + 1, issued_on=today)
                except IntegrityError:
                    if attempt == 2:
                        raise



        return self.create(kind=kind, number=last + 1, issued_on=today)
    
class Ticket(models.Model):

    class Kind(models.TextChoices):
        NORMAL = 'N', 'Normal'
        PREFERRED = 'P', 'Preferencial'

    kind = models.CharField('tipo', max_length=1, choices=Kind.choices)
    number = models.PositiveIntegerField('número')
    issued_on = models.DateField('emitida em', default=timezone.localdate, editable=False)
    created_at = models.DateTimeField('criado em', auto_now_add=True)

    objects = TicketManager()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['kind', 'number', 'issued_on'],
                name='unique_ticket_number_per_day',
            ),
        ]

    def __str__(self):
        return self.code

    @property
    def code(self):
        return f'{self.kind}{self.number:03d}'