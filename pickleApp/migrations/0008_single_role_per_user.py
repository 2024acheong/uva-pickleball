from django.db import migrations, models


def keep_latest_role_per_user(apps, schema_editor):
    UserRole = apps.get_model("pickleApp", "UserRole")

    user_ids = (
        UserRole.objects.values_list("user_id", flat=True)
        .distinct()
    )

    for user_id in user_ids:
        roles = UserRole.objects.filter(user_id=user_id).order_by("-assigned_at", "-id")
        keep = roles.first()
        if keep:
            roles.exclude(id=keep.id).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("pickleApp", "0007_announcement_created_at"),
    ]

    operations = [
        migrations.RunPython(keep_latest_role_per_user, migrations.RunPython.noop),
        migrations.AddConstraint(
            model_name="userrole",
            constraint=models.UniqueConstraint(
                fields=("user",),
                name="unique_role_per_user",
            ),
        ),
    ]
