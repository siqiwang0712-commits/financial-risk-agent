from django.contrib.auth.models import User
from django.db import models


class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    recovery = models.CharField(max_length=256)
    accepted = models.DateTimeField(auto_now_add=True)


class Job(models.Model):
    owner = models.ForeignKey(User, on_delete=models.CASCADE)
    token = models.UUIDField()
    company = models.CharField(max_length=160)
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)
    stage = models.CharField(max_length=100, default="Queued")
    rating = models.CharField(max_length=32, default="")
    score = models.FloatField(null=True)
    # Store exact serialized bytes as text. JSONB may re-encode numeric fields.
    record = models.TextField(default="")

    class Meta:
        constraints = [  # noqa: RUF012 - Django declarative metadata
            models.UniqueConstraint(fields=["owner", "token"], name="fr_user_job")
        ]
        indexes = [models.Index(fields=["owner", "-created"])]  # noqa: RUF012 - Django declarative metadata


class Watch(models.Model):
    owner = models.ForeignKey(User, on_delete=models.CASCADE)
    symbol = models.CharField(max_length=16)

    class Meta:
        constraints = [  # noqa: RUF012 - Django declarative metadata
            models.UniqueConstraint(fields=["owner", "symbol"], name="fr_owner_symbol")
        ]


class Bucket(models.Model):
    key = models.CharField(max_length=64, primary_key=True)
    count = models.PositiveIntegerField(default=0)
    created = models.DateTimeField(auto_now_add=True)
