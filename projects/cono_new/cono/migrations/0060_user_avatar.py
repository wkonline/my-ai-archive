from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('cono', '0059_alter_flowout_flow_number_and_more'),
    ]

    operations = [
        migrations.AddField(
            model_name='user',
            name='avatar',
            field=models.CharField(blank=True, max_length=255, null=True, verbose_name='头像'),
        ),
    ]
