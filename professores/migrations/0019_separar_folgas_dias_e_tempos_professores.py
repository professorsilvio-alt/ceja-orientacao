from django.db import migrations


def separar_folgas_dias_e_tempos_professores(apps, schema_editor):
    """
    Corrige registros existentes de OcorrenciaFolgaServidor (e DocumentoServidor)
    de professores para que lançamentos em dias não sejam convertidos em tempos de aula
    e lançamentos em tempos/minutos/horas não sejam convertidos em dias.
    """
    ContentType = apps.get_model('contenttypes', 'ContentType')
    OcorrenciaFolgaServidor = apps.get_model('professores', 'OcorrenciaFolgaServidor')
    DocumentoServidor = apps.get_model('professores', 'DocumentoServidor')

    ct_prof = ContentType.objects.filter(app_label='professores', model='professor').first()
    if not ct_prof:
        return

    folgas_prof = OcorrenciaFolgaServidor.objects.filter(content_type=ct_prof)
    for f in folgas_prof:
        unidade = (f.unidade or '').strip()
        if unidade in ('dias', 'dia_inteiro') or (not unidade and f.tempos_aula == 0 and f.minutos == 0):
            # Mantém estritamente em dias, zerando tempos/minutos convertidos indevidamente
            if f.unidade != 'dias' or f.tempos_aula != 0 or f.minutos != 0:
                f.unidade = 'dias'
                f.tempos_aula = 0
                f.minutos = 0
                f.save(update_fields=['unidade', 'tempos_aula', 'minutos'])
        elif unidade in ('tempos', 'minutos', 'horas'):
            # Mantém estritamente em tempos/minutos, zerando dias convertidos indevidamente
            changed = []
            if f.dias != 0:
                f.dias = 0
                changed.append('dias')
            if f.minutos == 0 and f.tempos_aula > 0:
                f.minutos = int(float(f.tempos_aula) * 50)
                changed.append('minutos')
            if changed:
                f.save(update_fields=changed)

    # Zera minutos_total em documentos de professores marcados como dia_inteiro/dias
    DocumentoServidor.objects.filter(
        content_type=ct_prof,
        abrangencia_tipo__in=['dia_inteiro', 'dias'],
    ).exclude(minutos_total=0).update(minutos_total=0)


class Migration(migrations.Migration):

    dependencies = [
        ('professores', '0018_documentoservidor_abrangencia_tipo_and_more'),
    ]

    operations = [
        migrations.RunPython(
            separar_folgas_dias_e_tempos_professores,
            migrations.RunPython.noop,
        ),
    ]
