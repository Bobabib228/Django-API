from django.db import migrations


def create_moderators(apps, schema_editor):
    group = apps.get_model("auth", "Group")
    group.objects.using(schema_editor.connection.alias).get_or_create(name="Модераторы")


class Migration(migrations.Migration):
    dependencies = [
        ("auth", "0012_alter_user_first_name_max_length"),
        ("materials", "0002_add_owners"),
    ]

    operations = [
        migrations.RunPython(create_moderators, reverse_code=migrations.RunPython.noop),
    ]
