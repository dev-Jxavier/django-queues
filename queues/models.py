from django.db import models, IntegrityError, transaction
from django.db.models import Max
from django.utils import timezone

# Create your models here.
class Counter(models.Model):
    name = models.CharField('nome', max_length=50, unique=True)
    is_open = models.BooleanField('aberto', default=False)

    class Meta:
        ordering = ['name']
        verbose_name = 'guichê'
        verbose_name_plural = 'guichês'

    def __str__(self):
        return self.name

    def current_ticket(self):
        return self.tickets.filter(status=Ticket.Status.CALLED).first()

    def join(self):
        self.is_open = True
        self.save(update_fields=['is_open'])

    @transaction.atomic
    def call_next(self):
        if not self.is_open:
            return None
        
        self._finish_current()
        waiting = Ticket.objects.waiting().select_for_update()
        ticket = (waiting.filter(kind=Ticket.Kind.PREFERRED).first() or waiting.filter(kind=Ticket.Kind.NORMAL).first())

        if ticket is None:
            return None

        ticket.status = Ticket.Status.CALLED
        ticket.counter = self
        ticket.called_at = timezone.now()
        ticket.save(update_fields=['status', 'counter','called_at'])
        return ticket

    def _finish_current(self):
        self.tickets.filter(status=Ticket.Status.CALLED).update(status=Ticket.Status.SERVED)

    @transaction.atomic
    def leave(self):
        self._finish_current()
        self.is_open = False
        self.save(update_fields=['is_open'])

class TicketQuerySet(models.QuerySet):
    def waiting(self):
        return self.filter(status=Ticket.Status.WAITING)

    def called(self):
        return self.filter(called_at__isnull=False)

class TicketManager(models.Manager.from_queryset(TicketQuerySet)):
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

    class Status(models.TextChoices):
        WAITING = 'waiting', 'Aguardando'
        CALLED = 'called', 'Em atendimento'
        SERVED = 'served', 'Atendida'

    kind = models.CharField('tipo', max_length=1, choices=Kind.choices)
    number = models.PositiveIntegerField('número')
    issued_on = models.DateField('emitida em', default=timezone.localdate, editable=False)
    created_at = models.DateTimeField('criado em', auto_now_add=True)
    status = models.CharField('Situação', max_length=10, choices=Status.choices, default=Status.WAITING)
    counter = models.ForeignKey(
        Counter, 
        verbose_name='guichê', 
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='tickets',
    )
    called_at = models.DateTimeField('chamada em', null=True, blank=True)

    objects = TicketManager()

    class Meta:
        ordering = ['created_at', 'id']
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