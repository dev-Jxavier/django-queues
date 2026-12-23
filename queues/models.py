from django.db import models

# Create your models here.
class Ticket(models.Model):

    class Kind(models.TextChoices):
        NORMAL = 'N', 'Normal'
        PREFERRED = 'P', 'Preferencial'

    kind = models.CharField('tipo', max_length=1, choices=Kind.choices)
    number = models.PositiveIntegerField('número')
    created_at = models.DateTimeField('criado em', auto_now_add=True)

    def __str__(self):
        return self.code

    @property
    def code(self):
        return f'{self.kind}{self.number:03d}'