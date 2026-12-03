from datetime import time
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from django.views.decorators.cache import never_cache
from django.contrib import messages
from django.utils import timezone
from django.db import models
from django.db.models import Q
from usuarios.views import diretor_required, quadro_horarios_required, verificar_primeiro_acesso
from .models import (
    Professor, HorarioProfessor, ConfiguracaoEscola, DisciplinaOfertada, 
    Disciplina, UnidadeEscolar, TurmaComponente, AlocacaoHorarioTurma, 
    recalcular_classificacao_professores, LOCAL_CHOICES, TIPO_ATIVIDADE_CHOICES
)
from .forms import (
    ProfessorForm, HorarioProfessorForm, ConfiguracaoEscolaForm, 
    UnidadeEscolarForm, TurmaComponenteForm
)


@login_required
@verificar_primeiro_acesso
def view_listar_professores(request):
    import re
    recalcular_classificacao_professores()

    status_filtro = request.GET.get('status', 'ativos')
    q = request.GET.get('q', '').strip()
    cpf_limpo = re.sub(r'\D', '', q)

    # Contadores
    total_ativos = Professor.objects.filter(ativo=True, situacao_matricula_1='ativo').count()
    total_inativos = Professor.objects.filter(
        models.Q(ativo=False) | ~models.Q(situacao_matricula_1='ativo')
    ).count()
    total_geral = Professor.objects.count()

    if status_filtro == 'inativos':
        professores = Professor.objects.filter(
            models.Q(ativo=False) | ~models.Q(situacao_matricula_1='ativo')
        ).order_by('nome_completo')
    elif status_filtro == 'todos':
        professores = Professor.objects.all().order_by('nome_completo')
    else:
        # Padrão: Apenas ativos na escola
        professores = Professor.objects.filter(
            ativo=True, situacao_matricula_1='ativo'
        ).order_by('classificacao')

    if q:
        query_filter = Q(nome_completo__icontains=q) | \
                       Q(matricula__icontains=q) | \
                       Q(matricula_acumulacao__icontains=q) | \
                       Q(id_vinculo__icontains=q) | \
                       Q(id_vinculo_acumulacao__icontains=q) | \
                       Q(cargo__icontains=q) | \
                       Q(disciplina_ingresso__icontains=q)
        if cpf_limpo:
            query_filter |= Q(cpf__icontains=cpf_limpo)
        professores = professores.filter(query_filter)

    return render(request, 'professores/listar.html', {
        'professores': professores,
        'status_filtro': status_filtro,
        'query': q,
        'total_ativos': total_ativos,
        'total_inativos': total_inativos,
        'total_geral': total_geral,
        'total': professores.count(),
    })


@diretor_required
def view_criar_professor(request):
    form = ProfessorForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        professor = form.save()
        recalcular_classificacao_professores()
        messages.success(request, f'Professor {professor.nome_completo} cadastrado com sucesso!')
        return redirect('detalhe_professor', pk=professor.pk)
    return render(request, 'professores/form.html', {
        'form': form, 'titulo': 'Novo Professor'
    })


@login_required
@verificar_primeiro_acesso
def view_detalhe_professor(request, pk):
    professor = get_object_or_404(Professor, pk=pk)
    horarios = professor.horarios.filter(
        ano_letivo=timezone.now().year
    ).order_by('dia_semana', 'hora_inicio')

    # Dados da Pasta Digital
    from django.contrib.contenttypes.models import ContentType
    from .models import DocumentoServidor, OcorrenciaFolgaServidor, AnotacaoServidor
    ct = ContentType.objects.get_for_model(Professor)

    documentos = DocumentoServidor.objects.filter(content_type=ct, object_id=professor.pk)
    folgas = OcorrenciaFolgaServidor.objects.filter(content_type=ct, object_id=professor.pk)
    anotacoes = AnotacaoServidor.objects.filter(content_type=ct, object_id=professor.pk)

    # Cálculo separado: Dias (sem conversão para tempos) e Tempos/Minutos (50 min cada)
    saldos = OcorrenciaFolgaServidor.calcular_saldos_professor(folgas)

    return render(request, 'professores/detalhe.html', {
        'professor': professor,
        'horarios': horarios,
        'documentos': documentos,
        'folgas': folgas,
        'anotacoes': anotacoes,
        'saldo_folgas': saldos['saldo_dias'],
        'total_creditos': saldos['cred_dias'],
        'total_usufruidos': saldos['usuf_dias'],
        'tem_mov_dias': saldos['tem_mov_dias'],
        'total_creditos_min': saldos['cred_min'],
        'total_usufruidos_min': saldos['usuf_min'],
        'saldo_min': saldos['saldo_min'],
        'total_creditos_tempos': saldos['t_cred'],
        'total_usufruidos_tempos': saldos['t_usuf'],
        'saldo_tempos': saldos['t_saldo'],
        'tem_mov_tempos': saldos['tem_mov_tempos'],
        'is_professor': True,
        'tipo_servidor': 'professor',
    })


# ── VIEWS DA PASTA DIGITAL DO SERVIDOR (DOCUMENTOS, FOLGAS, ANOTAÇÕES) ──────

def _validar_arquivo_documento(arquivo):
    """
    Valida que o arquivo enviado não está vazio (0 bytes) e, se for PDF,
    contém cabeçalho %PDF- válido, sempre reposicionando o ponteiro em 0.
    Retorna string de erro ou None se válido.
    """
    if not arquivo:
        return 'Por favor, selecione um arquivo.'
    if getattr(arquivo, 'size', 0) == 0:
        return (
            'O arquivo selecionado está vazio (0 bytes) e não pôde ser salvo. '
            'Verifique se o PDF original abre normalmente no seu computador (ou se já foi sincronizado no Google Drive) e tente novamente.'
        )
    nome_lower = (getattr(arquivo, 'name', '') or '').lower()
    if nome_lower.endswith('.pdf'):
        try:
            cabecalho = arquivo.read(1024)
            if b'%PDF-' not in cabecalho:
                return (
                    'O arquivo PDF selecionado está corrompido ou inválido (sem assinatura PDF). '
                    'Verifique o arquivo original no seu computador antes de reenviar.'
                )
        finally:
            try:
                arquivo.seek(0)
            except Exception:
                pass
    return None


@login_required
def view_adicionar_documento_servidor(request, tipo_servidor, pk):
    """Adiciona documento (atestado, licença, CI) à pasta digital do servidor."""
    if request.method == 'POST':
        titulo = request.POST.get('titulo', '').strip()
        categoria = request.POST.get('categoria', 'documento')
        data_documento = request.POST.get('data_documento') or timezone.now().date()
        observacoes = request.POST.get('observacoes', '').strip()
        arquivo = request.FILES.get('arquivo')

        if not titulo or not arquivo:
            messages.error(request, 'Por favor, informe o título e selecione o arquivo.')
            return redirect(request.META.get('HTTP_REFERER', 'dashboard'))

        erro_arq = _validar_arquivo_documento(arquivo)
        if erro_arq:
            messages.error(request, erro_arq)
            return redirect(request.META.get('HTTP_REFERER', 'dashboard'))

        if tipo_servidor == 'professor':
            model_cls = Professor
        elif tipo_servidor == 'adm':
            from funcionarios.models import FuncionarioAdministrativo
            model_cls = FuncionarioAdministrativo
        elif tipo_servidor == 'terc':
            from funcionarios.models import FuncionarioTerceirizado
            model_cls = FuncionarioTerceirizado
        else:
            messages.error(request, 'Tipo de servidor inválido.')
            return redirect('dashboard')

        from django.contrib.contenttypes.models import ContentType
        from .models import DocumentoServidor, OcorrenciaFolgaServidor
        servidor = get_object_or_404(model_cls, pk=pk)
        ct = ContentType.objects.get_for_model(model_cls)

        abrangencia_tipo = request.POST.get('abrangencia_tipo', 'dia_inteiro')
        try:
            quantidade_tempo = float(request.POST.get('quantidade_tempo', '1.0'))
        except (ValueError, TypeError):
            quantidade_tempo = 1.0

        is_prof = (tipo_servidor == 'professor')
        if is_prof:
            if abrangencia_tipo in ('dia_inteiro', 'dias'):
                # Lançamento em dias para professor NÃO deve ser convertido em tempos de aula
                minutos_calc = 0
            elif abrangencia_tipo == 'tempos':
                minutos_calc = int(quantidade_tempo * 50)
            elif abrangencia_tipo == 'minutos':
                minutos_calc = int(quantidade_tempo)
            elif abrangencia_tipo == 'horas':
                minutos_calc = int(quantidade_tempo * 60)
            else:
                minutos_calc = 0
        else:
            if abrangencia_tipo == 'horas':
                minutos_calc = int(quantidade_tempo * 60)
            elif abrangencia_tipo == 'minutos':
                minutos_calc = int(quantidade_tempo)
            else:
                minutos_calc = int(quantidade_tempo * 480)

        lancar_banco = request.POST.get('lancar_banco_horas') == '1' or request.POST.get('lancar_banco_horas') == 'on'
        folga_criada = None

        if lancar_banco and categoria in ('atestado', 'ausencia', 'folga'):
            if is_prof:
                if abrangencia_tipo in ('dia_inteiro', 'dias'):
                    unidade_folga = 'dias'
                    dias_f = quantidade_tempo
                    tempos_f = 0
                    minutos_folga = 0
                    d_str = f"{int(dias_f)}" if dias_f == int(dias_f) else f"{dias_f}"
                    desc_tempo = f"{d_str} dia(s)"
                else:
                    unidade_folga = abrangencia_tipo
                    tempos_f = round(minutos_calc / 50.0, 1)
                    dias_f = 0
                    minutos_folga = minutos_calc
                    t_desc = f"{int(tempos_f)} tempo(s)" if tempos_f == int(tempos_f) else f"{tempos_f} tempos"
                    desc_tempo = f"{t_desc} ({minutos_calc} min)"
            else:
                unidade_folga = 'dias' if abrangencia_tipo in ('dia_inteiro', 'dias') else abrangencia_tipo
                tempos_f = 0
                dias_f = quantidade_tempo if abrangencia_tipo in ('dia_inteiro', 'dias') else round(minutos_calc / 480.0, 1)
                minutos_folga = minutos_calc
                d_str = f"{int(dias_f)}" if dias_f == int(dias_f) else f"{dias_f}"
                desc_tempo = f"{d_str} dia(s)"

            folga_criada = OcorrenciaFolgaServidor.objects.create(
                content_type=ct,
                object_id=servidor.pk,
                tipo='usufruido' if categoria in ('atestado', 'ausencia') else 'credito',
                unidade=unidade_folga,
                dias=dias_f,
                tempos_aula=tempos_f,
                minutos=minutos_folga,
                motivo=f"{dict(DocumentoServidor.CATEGORIA_CHOICES).get(categoria, 'Documento')} — {titulo} ({desc_tempo})",
                data_ocorrencia=data_documento,
                observacoes=observacoes,
                criado_por=request.user
            )

        DocumentoServidor.objects.create(
            content_type=ct,
            object_id=servidor.pk,
            titulo=titulo,
            categoria=categoria,
            abrangencia_tipo=abrangencia_tipo,
            quantidade_tempo=quantidade_tempo,
            minutos_total=minutos_calc,
            lancar_banco_horas=lancar_banco,
            ocorrencia_folga=folga_criada,
            arquivo=arquivo,
            data_documento=data_documento,
            observacoes=observacoes,
            criado_por=request.user
        )
        msg_extra = " e registrado no Banco de Horas" if folga_criada else ""
        messages.success(request, f'Documento "{titulo}" anexado com sucesso{msg_extra}!')
    return redirect(request.META.get('HTTP_REFERER', 'dashboard'))


@login_required
def view_excluir_documento_servidor(request, pk):
    from .models import DocumentoServidor
    doc = get_object_or_404(DocumentoServidor, pk=pk)
    titulo = doc.titulo
    if doc.ocorrencia_folga:
        try:
            doc.ocorrencia_folga.delete()
        except Exception:
            pass
    doc.delete()
    messages.success(request, f'Documento "{titulo}" removido.')
    return redirect(request.META.get('HTTP_REFERER', 'dashboard'))


@login_required
def view_adicionar_folga_servidor(request, tipo_servidor, pk):
    """Lança crédito ou uso de folga/banco de horas na pasta do servidor."""
    if request.method == 'POST':
        tipo = request.POST.get('tipo', 'credito')
        unidade = request.POST.get('unidade', 'tempos' if tipo_servidor == 'professor' else 'dias')
        motivo = request.POST.get('motivo', '').strip()
        data_ocorrencia = request.POST.get('data_ocorrencia') or timezone.now().date()
        observacoes = request.POST.get('observacoes', '').strip()

        try:
            qtd = float(request.POST.get('quantidade') or request.POST.get('dias') or '1.0')
        except (ValueError, TypeError):
            qtd = 1.0

        if not motivo:
            messages.error(request, 'Por favor, informe o motivo/origem do lançamento de folga.')
            return redirect(request.META.get('HTTP_REFERER', 'dashboard'))

        if tipo_servidor == 'professor':
            model_cls = Professor
        elif tipo_servidor == 'adm':
            from funcionarios.models import FuncionarioAdministrativo
            model_cls = FuncionarioAdministrativo
        elif tipo_servidor == 'terc':
            from funcionarios.models import FuncionarioTerceirizado
            model_cls = FuncionarioTerceirizado
        else:
            messages.error(request, 'Tipo de servidor inválido.')
            return redirect('dashboard')

        from django.contrib.contenttypes.models import ContentType
        from .models import OcorrenciaFolgaServidor
        servidor = get_object_or_404(model_cls, pk=pk)
        ct = ContentType.objects.get_for_model(model_cls)

        is_prof = (tipo_servidor == 'professor')
        if is_prof:
            if unidade in ('dias', 'dia_inteiro'):
                # Lançamento em dias para professor permanece estritamente em dias (sem conversão para tempos)
                unidade = 'dias'
                dias_val = qtd
                tempos_val = 0
                minutos_val = 0
            else:
                dias_val = 0
                if unidade == 'tempos':
                    tempos_val = qtd
                    minutos_val = int(qtd * 50)
                elif unidade == 'minutos':
                    minutos_val = int(qtd)
                    tempos_val = round(minutos_val / 50.0, 1)
                else:  # horas
                    minutos_val = int(qtd * 60)
                    tempos_val = round(minutos_val / 50.0, 1)
        else:
            tempos_val = 0
            if unidade == 'horas':
                minutos_val = int(qtd * 60)
                dias_val = round(qtd / 8.0, 1)
            elif unidade == 'minutos':
                minutos_val = int(qtd)
                dias_val = round(minutos_val / 480.0, 1)
            else: # dias
                unidade = 'dias'
                dias_val = qtd
                minutos_val = int(dias_val * 480)

        OcorrenciaFolgaServidor.objects.create(
            content_type=ct,
            object_id=servidor.pk,
            tipo=tipo,
            unidade=unidade,
            dias=dias_val,
            tempos_aula=tempos_val,
            minutos=minutos_val,
            motivo=motivo,
            data_ocorrencia=data_ocorrencia,
            observacoes=observacoes,
            criado_por=request.user
        )
        messages.success(request, 'Lançamento de folga/banco de horas registrado com sucesso!')
    return redirect(request.META.get('HTTP_REFERER', 'dashboard'))


@login_required
def view_excluir_folga_servidor(request, pk):
    from .models import OcorrenciaFolgaServidor
    folga = get_object_or_404(OcorrenciaFolgaServidor, pk=pk)
    folga.delete()
    messages.success(request, 'Lançamento de folga removido.')
    return redirect(request.META.get('HTTP_REFERER', 'dashboard'))


@login_required
def view_adicionar_anotacao_servidor(request, tipo_servidor, pk):
    """Adiciona uma anotação ao histórico da pasta do servidor."""
    if request.method == 'POST':
        texto = request.POST.get('texto', '').strip()
        if not texto:
            messages.error(request, 'Digite o texto da anotação.')
            return redirect(request.META.get('HTTP_REFERER', 'dashboard'))

        if tipo_servidor == 'professor':
            model_cls = Professor
        elif tipo_servidor == 'adm':
            from funcionarios.models import FuncionarioAdministrativo
            model_cls = FuncionarioAdministrativo
        elif tipo_servidor == 'terc':
            from funcionarios.models import FuncionarioTerceirizado
            model_cls = FuncionarioTerceirizado
        else:
            messages.error(request, 'Tipo de servidor inválido.')
            return redirect('dashboard')

        from django.contrib.contenttypes.models import ContentType
        from .models import AnotacaoServidor
        servidor = get_object_or_404(model_cls, pk=pk)
        ct = ContentType.objects.get_for_model(model_cls)

        titulo = request.POST.get('titulo', '').strip()
        categoria = request.POST.get('categoria', 'geral')
        data_registro = request.POST.get('data_registro') or timezone.now().date()

        AnotacaoServidor.objects.create(
            content_type=ct,
            object_id=servidor.pk,
            titulo=titulo,
            categoria=categoria,
            data_registro=data_registro,
            texto=texto,
            criado_por=request.user
        )
        messages.success(request, 'Observação / anotação registrada com sucesso.')
    return redirect(request.META.get('HTTP_REFERER', 'dashboard'))


@login_required
def view_editar_documento_servidor(request, pk):
    """Edita os dados de um documento/atestado na pasta digital do servidor."""
    from .models import DocumentoServidor
    doc = get_object_or_404(DocumentoServidor, pk=pk)
    if request.method == 'POST':
        titulo = request.POST.get('titulo', '').strip()
        categoria = request.POST.get('categoria', doc.categoria)
        data_documento = request.POST.get('data_documento') or doc.data_documento
        observacoes = request.POST.get('observacoes', '').strip()
        arquivo = request.FILES.get('arquivo')

        if not titulo:
            messages.error(request, 'O título não pode ficar em branco.')
            return redirect(request.META.get('HTTP_REFERER', 'dashboard'))

        if arquivo:
            erro_arq = _validar_arquivo_documento(arquivo)
            if erro_arq:
                messages.error(request, erro_arq)
                return redirect(request.META.get('HTTP_REFERER', 'dashboard'))

        abrangencia_tipo = request.POST.get('abrangencia_tipo', doc.abrangencia_tipo)
        try:
            quantidade_tempo = float(request.POST.get('quantidade_tempo', doc.quantidade_tempo))
        except (ValueError, TypeError):
            quantidade_tempo = float(doc.quantidade_tempo)

        is_prof = (doc.content_type.model == 'professor')
        if is_prof:
            if abrangencia_tipo in ('dia_inteiro', 'dias'):
                minutos_calc = 0
            elif abrangencia_tipo == 'tempos':
                minutos_calc = int(quantidade_tempo * 50)
            elif abrangencia_tipo == 'minutos':
                minutos_calc = int(quantidade_tempo)
            elif abrangencia_tipo == 'horas':
                minutos_calc = int(quantidade_tempo * 60)
            else:
                minutos_calc = 0
        else:
            if abrangencia_tipo == 'horas':
                minutos_calc = int(quantidade_tempo * 60)
            elif abrangencia_tipo == 'minutos':
                minutos_calc = int(quantidade_tempo)
            else:
                minutos_calc = int(quantidade_tempo * 480)

        doc.titulo = titulo
        doc.categoria = categoria
        doc.abrangencia_tipo = abrangencia_tipo
        doc.quantidade_tempo = quantidade_tempo
        doc.minutos_total = minutos_calc
        doc.data_documento = data_documento
        doc.observacoes = observacoes
        if arquivo:
            doc.arquivo = arquivo
        doc.save()

        if doc.ocorrencia_folga:
            folga = doc.ocorrencia_folga
            folga.data_ocorrencia = data_documento
            if is_prof:
                if abrangencia_tipo in ('dia_inteiro', 'dias'):
                    folga.unidade = 'dias'
                    folga.dias = quantidade_tempo
                    folga.tempos_aula = 0
                    folga.minutos = 0
                    d_str = f"{int(quantidade_tempo)}" if quantidade_tempo == int(quantidade_tempo) else f"{quantidade_tempo}"
                    desc_tempo = f"{d_str} dia(s)"
                else:
                    folga.unidade = abrangencia_tipo
                    tempos_f = round(minutos_calc / 50.0, 1)
                    folga.tempos_aula = tempos_f
                    folga.dias = 0
                    folga.minutos = minutos_calc
                    t_desc = f"{int(tempos_f)} tempo(s)" if tempos_f == int(tempos_f) else f"{tempos_f} tempos"
                    desc_tempo = f"{t_desc} ({minutos_calc} min)"
            else:
                folga.unidade = 'dias' if abrangencia_tipo in ('dia_inteiro', 'dias') else abrangencia_tipo
                folga.tempos_aula = 0
                folga.dias = quantidade_tempo if abrangencia_tipo in ('dia_inteiro', 'dias') else round(minutos_calc / 480.0, 1)
                folga.minutos = minutos_calc
                d_str = f"{int(folga.dias)}" if folga.dias == int(folga.dias) else f"{folga.dias}"
                desc_tempo = f"{d_str} dia(s)"
            folga.motivo = f"{dict(DocumentoServidor.CATEGORIA_CHOICES).get(categoria, 'Documento')} — {titulo} ({desc_tempo})"
            folga.observacoes = observacoes
            folga.save()

        messages.success(request, f'Documento "{titulo}" atualizado com sucesso!')
    return redirect(request.META.get('HTTP_REFERER', 'dashboard'))


@login_required
def view_editar_folga_servidor(request, pk):
    """Edita os dados de um lançamento de folga/compensação."""
    from .models import OcorrenciaFolgaServidor
    folga = get_object_or_404(OcorrenciaFolgaServidor, pk=pk)
    if request.method == 'POST':
        tipo = request.POST.get('tipo', folga.tipo)
        unidade = request.POST.get('unidade', folga.unidade)
        motivo = request.POST.get('motivo', '').strip() or folga.motivo
        data_ocorrencia = request.POST.get('data_ocorrencia') or folga.data_ocorrencia
        observacoes = request.POST.get('observacoes', '').strip()

        try:
            qtd = float(request.POST.get('quantidade') or request.POST.get('dias') or folga.quantidade_original)
        except (ValueError, TypeError):
            qtd = float(folga.quantidade_original)

        is_prof = folga.is_professor
        if is_prof:
            if unidade in ('dias', 'dia_inteiro'):
                # Lançamento em dias para professor permanece estritamente em dias (sem conversão para tempos)
                unidade = 'dias'
                dias_val = qtd
                tempos_val = 0
                minutos_val = 0
            else:
                dias_val = 0
                if unidade == 'tempos':
                    tempos_val = qtd
                    minutos_val = int(qtd * 50)
                elif unidade == 'minutos':
                    minutos_val = int(qtd)
                    tempos_val = round(minutos_val / 50.0, 1)
                else:  # horas
                    minutos_val = int(qtd * 60)
                    tempos_val = round(minutos_val / 50.0, 1)
        else:
            tempos_val = 0
            if unidade == 'horas':
                minutos_val = int(qtd * 60)
                dias_val = round(qtd / 8.0, 1)
            elif unidade == 'minutos':
                minutos_val = int(qtd)
                dias_val = round(minutos_val / 480.0, 1)
            else:
                unidade = 'dias'
                dias_val = qtd
                minutos_val = int(dias_val * 480)

        folga.tipo = tipo
        folga.unidade = unidade
        folga.dias = dias_val
        folga.tempos_aula = tempos_val
        folga.minutos = minutos_val
        folga.motivo = motivo
        folga.data_ocorrencia = data_ocorrencia
        folga.observacoes = observacoes
        folga.save()
        messages.success(request, 'Lançamento de folga/banco de horas atualizado com sucesso!')
    return redirect(request.META.get('HTTP_REFERER', 'dashboard'))


@login_required
def view_editar_anotacao_servidor(request, pk):
    """Edita o texto de uma anotação na pasta do servidor."""
    from .models import AnotacaoServidor
    note = get_object_or_404(AnotacaoServidor, pk=pk)
    if request.method == 'POST':
        texto = request.POST.get('texto', '').strip()
        if not texto:
            messages.error(request, 'A anotação não pode ficar em branco.')
            return redirect(request.META.get('HTTP_REFERER', 'dashboard'))

        note.texto = texto
        note.titulo = request.POST.get('titulo', '').strip()
        note.categoria = request.POST.get('categoria', note.categoria or 'geral')
        data_registro = request.POST.get('data_registro')
        if data_registro:
            note.data_registro = data_registro
        note.save()
        messages.success(request, 'Observação / anotação atualizada com sucesso!')
    return redirect(request.META.get('HTTP_REFERER', 'dashboard'))


@login_required
def view_excluir_anotacao_servidor(request, pk):
    """Remove uma anotação da pasta do servidor."""
    from .models import AnotacaoServidor
    note = get_object_or_404(AnotacaoServidor, pk=pk)
    note.delete()
    messages.success(request, 'Anotação removida com sucesso.')
    return redirect(request.META.get('HTTP_REFERER', 'dashboard'))


@login_required
def view_atualizar_observacoes_gerais_professor(request, pk):
    """Atualiza o campo de observações gerais na ficha do professor."""
    professor = get_object_or_404(Professor, pk=pk)
    if request.method == 'POST':
        observacoes = request.POST.get('observacoes', '').strip()
        professor.observacoes = observacoes
        professor.save(update_fields=['observacoes'])
        messages.success(request, 'Observações gerais da ficha salvas com sucesso!')
    referer = request.META.get('HTTP_REFERER')
    if referer:
        return redirect(referer)
    return redirect('detalhe_professor', pk=pk)


@diretor_required
def view_editar_professor(request, pk):
    professor = get_object_or_404(Professor, pk=pk)
    form = ProfessorForm(request.POST or None, request.FILES or None, instance=professor)
    if request.method == 'POST' and form.is_valid():
        form.save()
        recalcular_classificacao_professores()
        messages.success(request, 'Dados do professor atualizados.')
        return redirect('detalhe_professor', pk=professor.pk)
    return render(request, 'professores/form.html', {
        'form': form,
        'titulo': f'Editar: {professor.nome_completo}',
        'professor': professor,
    })


@login_required
@verificar_primeiro_acesso
def view_horarios_professor(request, pk):
    """
    Permite ao professor informar sua disponibilidade/expediente de horário
    e visualizar todas as suas aulas alocadas no Quadro de Horários da escola.
    Diretor pode ver e aprovar os horários de todos.
    """
    professor = get_object_or_404(Professor, pk=pk)
    try:
        ano = int(request.GET.get('ano', timezone.now().year))
    except (ValueError, TypeError):
        ano = timezone.now().year

    # Professores, Coordenadores e Orientadores só podem ver/editar seus próprios horários
    if request.user.perfil in ['professor', 'coordenador_pedagogico', 'orientador_educacional']:
        if professor.cpf != request.user.cpf:
            messages.error(request, 'Você só pode editar seus próprios horários.')
            return redirect('dashboard')

    # 1. Horários manuais / expediente / atendimento
    horarios = professor.horarios.filter(ano_letivo=ano).order_by('dia_semana', 'hora_inicio')

    # 2. Aulas alocadas no Quadro de Horários das Turmas (Grade Curricular)
    alocacoes_qs = AlocacaoHorarioTurma.objects.filter(
        Q(professor=professor) | Q(professor_2=professor),
        turma__configuracao__ano_letivo=ano
    ).select_related('turma', 'turma__configuracao', 'turma__configuracao__unidade', 'professor', 'professor_2')

    dia_order = {'seg': 1, 'ter': 2, 'qua': 3, 'qui': 4, 'sex': 5, 'sab': 6, 'dom': 7}
    alocacoes = sorted(
        alocacoes_qs,
        key=lambda x: (dia_order.get(x.dia_semana_codigo, 99), x.hora_inicio)
    )

    for al in alocacoes:
        if al.professor == professor:
            al.minha_matricula = al.vinculo_matricula_1
            al.parceiro = al.professor_2
        else:
            al.minha_matricula = al.vinculo_matricula_2
            al.parceiro = al.professor
        al.eh_coregencia = bool(al.professor and al.professor_2)

    total_tempos_alocados = len(alocacoes)
    tempos_mat1 = sum(1 for al in alocacoes if al.minha_matricula == 1)
    tempos_mat2 = sum(1 for al in alocacoes if al.minha_matricula == 2)
    tempos_esperados = professor.total_tempos_aula

    minutos_aulas = sum(al.duracao_minutos for al in alocacoes)
    horas_aulas = round(minutos_aulas / 60.0, 1)

    minutos_admin = sum(h.duracao_minutos for h in horarios)
    horas_admin = round(minutos_admin / 60.0, 1)

    total_minutos = minutos_aulas + minutos_admin
    total_horas = round(total_minutos / 60.0, 1)
    ch_esperada = professor.ch_administrativa or professor.ch_total or 0
    pct_cumprida = min(100, int((total_horas / ch_esperada) * 100)) if ch_esperada else 0

    # 3. Monta a AGENDA SEMANAL estruturada de Segunda a Sexta (com Sábado/Domingo se houver atividade)
    dias_semana_base = [
        ('seg', 'Segunda-feira', 'Segunda'),
        ('ter', 'Terça-feira', 'Terça'),
        ('qua', 'Quarta-feira', 'Quarta'),
        ('qui', 'Quinta-feira', 'Quinta'),
        ('sex', 'Sexta-feira', 'Sexta'),
    ]
    tem_sab = any(al.dia_semana_codigo == 'sab' for al in alocacoes) or any(h.dia_semana_codigo == 'sab' for h in horarios)
    tem_dom = any(al.dia_semana_codigo == 'dom' for al in alocacoes) or any(h.dia_semana_codigo == 'dom' for h in horarios)
    if tem_sab:
        dias_semana_base.append(('sab', 'Sábado', 'Sábado'))
    if tem_dom:
        dias_semana_base.append(('dom', 'Domingo', 'Domingo'))

    agenda_semanal = []
    for cod_dia, nome_dia, abrev_dia in dias_semana_base:
        aulas_dia = [al for al in alocacoes if al.dia_semana_codigo == cod_dia]
        admin_dia = [h for h in horarios if h.dia_semana_codigo == cod_dia]

        itens_dia = []
        for al in aulas_dia:
            itens_dia.append({
                'tipo': 'aula',
                'hora_inicio': al.hora_inicio,
                'hora_fim': al.hora_fim_calculada,
                'duracao_minutos': al.duracao_minutos,
                'alocacao': al,
            })
        for h in admin_dia:
            itens_dia.append({
                'tipo': 'expediente',
                'hora_inicio': h.hora_inicio,
                'hora_fim': h.hora_fim,
                'duracao_minutos': h.duracao_minutos,
                'horario': h,
            })
        itens_dia.sort(key=lambda x: x['hora_inicio'])

        tem_atividades = len(itens_dia) > 0
        hora_entrada = None
        hora_saida = None
        minutos_dia = sum(it['duracao_minutos'] for it in itens_dia)
        horas_dia = round(minutos_dia / 60.0, 1)

        if tem_atividades:
            hora_entrada = itens_dia[0]['hora_inicio']
            hora_saida = max(it['hora_fim'] for it in itens_dia)

        agenda_semanal.append({
            'cod_dia': cod_dia,
            'nome_dia': nome_dia,
            'abrev_dia': abrev_dia,
            'tem_atividades': tem_atividades,
            'hora_entrada': hora_entrada,
            'hora_saida': hora_saida,
            'total_tempos': len(aulas_dia),
            'horas_dia': horas_dia,
            'itens': itens_dia,
        })

    dias_trabalhados = sum(1 for d in agenda_semanal if d['tem_atividades'])

    # Pré-configura tipo_atividade e local sugerido para servidores administrativos
    initial_data = {'ano_letivo': ano}
    if professor.is_desviado_administrativo:
        initial_data['tipo_atividade'] = 'administrativa'
        local_map = {
            'diretor_geral': 'direcao_geral',
            'diretor_adjunto': 'direcao_adjunta',
            'coordenador_pedagogico': 'coordenacao_pedagogica',
            'orientador_educacional': 'orientacao_educacional',
            'assistente_departamento_pessoal': 'departamento_pessoal',
        }
        if professor.funcao_administrativa in local_map:
            initial_data['local'] = local_map[professor.funcao_administrativa]

    form = HorarioProfessorForm(request.POST or None, initial=initial_data)

    if request.method == 'POST' and form.is_valid():
        horario = form.save(commit=False)
        horario.professor = professor
        horario.aprovado = False  # Requer aprovação do diretor
        horario.save()
        messages.success(request, 'Horário adicionado. Aguardando aprovação da direção.')
        return redirect(f"{reverse('horarios_professor', kwargs={'pk': professor.pk})}?ano={ano}")

    return render(request, 'professores/horarios.html', {
        'professor': professor,
        'horarios': horarios,
        'alocacoes': alocacoes,
        'agenda_semanal': agenda_semanal,
        'dias_trabalhados': dias_trabalhados,
        'total_tempos_alocados': total_tempos_alocados,
        'tempos_mat1': tempos_mat1,
        'tempos_mat2': tempos_mat2,
        'tempos_esperados': tempos_esperados,
        'horas_aulas': horas_aulas,
        'horas_admin': horas_admin,
        'form': form,
        'ano': ano,
        'total_horas': total_horas,
        'ch_esperada': ch_esperada,
        'pct_cumprida': pct_cumprida,
        'is_diretor': request.user.perfil == 'diretor' or request.user.is_superuser,
        'unidades': UnidadeEscolar.objects.all(),
        'local_choices': LOCAL_CHOICES,
        'tipo_atividade_choices': TIPO_ATIVIDADE_CHOICES,
    })


@diretor_required
def view_aprovar_horario(request, horario_pk):
    horario = get_object_or_404(HorarioProfessor, pk=horario_pk)
    horario.aprovado = True
    horario.save(update_fields=['aprovado'])
    messages.success(request, f'Horário de {horario.professor.nome_curto} aprovado.')
    return redirect(f"{reverse('horarios_professor', kwargs={'pk': horario.professor.pk})}?ano={horario.ano_letivo}")


@login_required
def view_editar_horario(request, horario_pk):
    horario = get_object_or_404(HorarioProfessor, pk=horario_pk)
    prof_pk = horario.professor.pk
    ano_letivo = horario.ano_letivo

    is_direcao = request.user.perfil == 'diretor' or request.user.is_superuser
    if not is_direcao and horario.professor.cpf != request.user.cpf:
        messages.error(request, 'Você só pode editar seus próprios horários.')
        return redirect('dashboard')

    if request.method == 'POST':
        form = HorarioProfessorForm(request.POST, instance=horario)
        if form.is_valid():
            h = form.save()
            messages.success(request, f'Horário de {h.get_dia_semana_display()} atualizado com sucesso!')
            return redirect(f"{reverse('horarios_professor', kwargs={'pk': prof_pk})}?ano={h.ano_letivo}")
        else:
            errors = ' '.join(f'{field}: {", ".join(errs)}' for field, errs in form.errors.items())
            messages.error(request, f'Erro ao atualizar horário: {errors}')
            return redirect(f"{reverse('horarios_professor', kwargs={'pk': prof_pk})}?ano={ano_letivo}")

    # Fallback GET
    return redirect(f"{reverse('horarios_professor', kwargs={'pk': prof_pk})}?ano={ano_letivo}")


@login_required
def view_remover_horario(request, horario_pk):
    horario = get_object_or_404(HorarioProfessor, pk=horario_pk)
    prof_pk = horario.professor.pk
    ano_letivo = horario.ano_letivo

    is_direcao = request.user.perfil == 'diretor' or request.user.is_superuser
    if not is_direcao and horario.professor.cpf != request.user.cpf:
        messages.error(request, 'Você só pode remover seus próprios horários.')
        return redirect('dashboard')

    horario.delete()
    messages.success(request, 'Horário removido.')
    return redirect(f"{reverse('horarios_professor', kwargs={'pk': prof_pk})}?ano={ano_letivo}")


@diretor_required
def view_configuracao_escola(request):
    unidades = UnidadeEscolar.objects.filter(ativo=True).order_by('tipo', 'nome')
    sede_padrao = unidades.filter(tipo='sede').first() or unidades.first()

    if not sede_padrao:
        sede_padrao = UnidadeEscolar.objects.create(
            nome="CEJA Professora Rosa Soares - Sede",
            tipo="sede",
            codigo="SEDE"
        )
        unidades = UnidadeEscolar.objects.filter(ativo=True).order_by('tipo', 'nome')

    unidade_id = request.GET.get('unidade') or request.POST.get('unidade_id')
    if unidade_id:
        unidade_atual = get_object_or_404(UnidadeEscolar, pk=unidade_id)
    else:
        unidade_atual = sede_padrao

    if request.method == 'POST' and request.POST.get('action') == 'nova_unidade':
        unidade_form = UnidadeEscolarForm(request.POST)
        if unidade_form.is_valid():
            nueva_u = unidade_form.save()
            messages.success(request, f'Unidade Vinculada "{nueva_u.nome}" cadastrada com sucesso!')
            return redirect(f'/professores/configuracao/?unidade={nueva_u.pk}')
    else:
        unidade_form = UnidadeEscolarForm(initial={'tipo': 'vinculada'})

    ano_req = request.GET.get('ano') or timezone.now().year
    try:
        ano_req = int(ano_req)
    except ValueError:
        ano_req = timezone.now().year

    config, _ = ConfiguracaoEscola.objects.get_or_create(
        unidade=unidade_atual,
        ano_letivo=ano_req,
        defaults={
            'ativo': True,
            'duracao_hora_aula': 50,
            'horario_abertura': '08:50',
            'horario_fechamento': '20:30',
            'seg_abertura': '08:50', 'seg_fechamento': '20:30',
            'ter_abertura': '08:50', 'ter_fechamento': '20:30',
            'qua_abertura': '08:50', 'qua_fechamento': '20:30',
            'qui_abertura': '08:50', 'qui_fechamento': '20:30',
            'sex_abertura': '08:50', 'sex_fechamento': '17:00',
            'func_segunda': True,
            'func_terca': True,
            'func_quarta': True,
            'func_quinta': True,
            'func_sexta': True,
        }
    )

    disciplinas = Disciplina.objects.all().order_by('nome')
    for disc in disciplinas:
        DisciplinaOfertada.objects.get_or_create(
            configuracao=config,
            disciplina=disc,
            defaults={'horas_aula_semanais': 4, 'carga_horaria_total': 80, 'ativo': True}
        )

    form = ConfiguracaoEscolaForm(request.POST or None, instance=config)

    if request.method == 'POST' and (request.POST.get('action') == 'salvar_config' or not request.POST.get('action')):
        if form.is_valid():
            config = form.save(commit=False)
            config.unidade = unidade_atual
            config.save()
            
            ofertas = DisciplinaOfertada.objects.filter(configuracao=config)
            for of in ofertas:
                ativo_key = f'disc_ativo_{of.pk}'
                ha_key = f'disc_ha_{of.pk}'
                ch_key = f'disc_ch_{of.pk}'
                
                of.ativo = ativo_key in request.POST
                if ha_key in request.POST:
                    try:
                        of.horas_aula_semanais = int(request.POST[ha_key])
                    except ValueError:
                        pass
                if ch_key in request.POST:
                    try:
                        of.carga_horaria_total = int(request.POST[ch_key])
                    except ValueError:
                        pass
                of.save()

                if of.ativo:
                    # Sincroniza os tempos requeridos nas turmas atreladas a esta disciplina ofertada
                    TurmaComponente.objects.filter(configuracao=config, disciplina_ofertada=of).update(tempos_requeridos=of.horas_aula_semanais)
                else:
                    # Se a disciplina foi desmarcada na matriz e não possui alocações, remove a turma correspondente
                    turmas_inativas = TurmaComponente.objects.filter(configuracao=config, disciplina_ofertada=of)
                    for ti in turmas_inativas:
                        if ti.tempos_alocados == 0:
                            ti.delete()

            messages.success(request, f'Configurações de {unidade_atual.nome} ({config.ano_letivo}) salvas com sucesso!')
            return redirect(f'/professores/configuracao/?unidade={unidade_atual.pk}&ano={config.ano_letivo}')

    ofertas = DisciplinaOfertada.objects.filter(configuracao=config).select_related('disciplina').order_by('disciplina__nome')
    anos_cadastrados = ConfiguracaoEscola.objects.filter(unidade=unidade_atual).values_list('ano_letivo', flat=True).order_by('-ano_letivo')

    return render(request, 'professores/configuracao_escola.html', {
        'form': form,
        'config': config,
        'ofertas': ofertas,
        'unidades': unidades,
        'unidade_atual': unidade_atual,
        'unidade_form': unidade_form,
        'anos_cadastrados': anos_cadastrados,
        'ano_selecionado': config.ano_letivo,
    })


# ── Módulo de Quadro de Horários & Alocação ────────────────────────────────────

@quadro_horarios_required
@never_cache
def view_listar_quadro_horarios(request):
    """Painel principal do Quadro de Horários por Unidade e Ano Letivo."""
    unidades = UnidadeEscolar.objects.filter(ativo=True).order_by('tipo', 'nome')
    sede_padrao = unidades.filter(tipo='sede').first() or unidades.first()

    if not sede_padrao:
        sede_padrao = UnidadeEscolar.objects.create(
            nome="CEJA Professora Rosa Soares - Sede",
            tipo="sede",
            codigo="SEDE"
        )
        unidades = UnidadeEscolar.objects.filter(ativo=True).order_by('tipo', 'nome')

    unidade_id = request.GET.get('unidade') or request.POST.get('unidade_id')
    if unidade_id:
        unidade_atual = get_object_or_404(UnidadeEscolar, pk=unidade_id)
    else:
        unidade_atual = sede_padrao

    ano_req = request.GET.get('ano') or timezone.now().year
    try:
        ano_req = int(ano_req)
    except ValueError:
        ano_req = timezone.now().year

    config, _ = ConfiguracaoEscola.objects.get_or_create(
        unidade=unidade_atual,
        ano_letivo=ano_req,
        defaults={'ativo': True, 'duracao_hora_aula': 50}
    )

    pode_editar = request.user.perfil == 'diretor' or request.user.is_superuser
    if request.method == 'POST' and not pode_editar:
        messages.error(request, 'Apenas a Direção possui permissão para criar ou alterar turmas.')
        return redirect(f'/professores/horarios/quadro/?unidade={unidade_atual.pk}&ano={config.ano_letivo}')

    # Ação POST: Criar nova turma/componente
    if request.method == 'POST' and request.POST.get('action') == 'nova_turma':
        turma_form = TurmaComponenteForm(request.POST)
        if turma_form.is_valid():
            turma = turma_form.save(commit=False)
            turma.configuracao = config
            turma.save()
            messages.success(request, f'Turma/Componente "{turma.codigo_turma}" criada com sucesso!')
            return redirect(f'/professores/horarios/quadro/?unidade={unidade_atual.pk}&ano={config.ano_letivo}')
    # Ação POST: Gerar turmas automáticas a partir das disciplinas ofertadas (apenas ativas)
    elif request.method == 'POST' and request.POST.get('action') == 'gerar_automaticas':
        ofertas = DisciplinaOfertada.objects.filter(configuracao=config, ativo=True)
        criadas = 0
        for of in ofertas:
            cod_sugerido = f'CEJAS-{of.disciplina.nome[:3].upper()}'
            _, created = TurmaComponente.objects.get_or_create(
                configuracao=config,
                disciplina_ofertada=of,
                defaults={
                    'codigo_turma': cod_sugerido,
                    'area': of.disciplina.area or 'Geral',
                    'trilha_nucleo': 'COMPONENTE CURRICULAR',
                    'disciplina_nome': of.disciplina.nome,
                    'tempos_requeridos': of.horas_aula_semanais,
                }
            )
            if created:
                criadas += 1
        if criadas > 0:
            messages.success(request, f'{criadas} turma(s)/componente(s) gerada(s) com sucesso!')
        else:
            messages.info(request, 'Todas as disciplinas ofertadas já possuem turmas criadas.')
        return redirect(f'/professores/horarios/quadro/?unidade={unidade_atual.pk}&ano={config.ano_letivo}')
    else:
        turma_form = TurmaComponenteForm()

    from django.db.models import Q
    # Filtra apenas turmas manuais OU atreladas a disciplinas ofertadas ativas
    turmas = TurmaComponente.objects.filter(
        configuracao=config
    ).filter(
        Q(disciplina_ofertada__isnull=True) | Q(disciplina_ofertada__ativo=True)
    ).prefetch_related('alocacoes', 'alocacoes__professor', 'alocacoes__professor_2')
    anos_cadastrados = ConfiguracaoEscola.objects.filter(unidade=unidade_atual).values_list('ano_letivo', flat=True).order_by('-ano_letivo')

    # Estatísticas
    total_turmas = turmas.count()
    turmas_ok = sum(1 for t in turmas if t.status_ok)
    turmas_pendentes = total_turmas - turmas_ok

    return render(request, 'professores/quadro_horarios_list.html', {
        'config': config,
        'unidades': unidades,
        'unidade_atual': unidade_atual,
        'anos_cadastrados': anos_cadastrados,
        'ano_selecionado': config.ano_letivo,
        'turmas': turmas,
        'turma_form': turma_form,
        'total_turmas': total_turmas,
        'turmas_ok': turmas_ok,
        'turmas_pendentes': turmas_pendentes,
        'pode_editar': pode_editar,
        'is_diretor': pode_editar,
    })


@quadro_horarios_required
@never_cache
def view_grade_turma(request, pk):
    """Tela interativa da Grade Horária de uma Turma/Componente."""
    turma = get_object_or_404(TurmaComponente, pk=pk)
    config = turma.configuracao
    unidade = config.unidade

    # Dias da semana configurados
    DIAS_MAP = [
        ('segunda', 'SEGUNDA', config.func_segunda, config.seg_abertura, config.seg_fechamento),
        ('terca', 'TERÇA', config.func_terca, config.ter_abertura, config.ter_fechamento),
        ('quarta', 'QUARTA', config.func_quarta, config.qua_abertura, config.qua_fechamento),
        ('quinta', 'QUINTA', config.func_quinta, config.qui_abertura, config.qui_fechamento),
        ('sexta', 'SEXTA', config.func_sexta, config.sex_abertura, config.sex_fechamento),
    ]
    if config.func_sabado:
        DIAS_MAP.append(('sabado', 'SÁBADO', True, config.sab_abertura, config.sab_fechamento))
    if config.func_domingo:
        DIAS_MAP.append(('domingo', 'DOMINGO', True, config.dom_abertura, config.dom_fechamento))

    # Intervalos padrão de 50 minutos
    SLOTS = [
        (time(8, 0), time(8, 50), "08:00 / 08:50"),
        (time(8, 50), time(9, 40), "08:50 / 09:40"),
        (time(9, 40), time(10, 30), "09:40 / 10:30"),
        (time(10, 30), time(11, 20), "10:30 / 11:20"),
        (time(11, 20), time(12, 10), "11:20 / 12:10"),
        (time(12, 10), time(13, 0), "12:10 / 13:00"),
        (time(13, 0), time(13, 50), "13:00 / 13:50"),
        (time(13, 50), time(14, 40), "13:50 / 14:40"),
        (time(14, 40), time(15, 30), "14:40 / 15:30"),
        (time(15, 30), time(16, 20), "15:30 / 16:20"),
        (time(16, 20), time(17, 10), "16:20 / 17:10"),
        (time(17, 10), time(18, 0), "17:10 / 18:00"),
        (time(18, 0), time(18, 50), "18:00 / 18:50"),
        (time(18, 50), time(19, 40), "18:50 / 19:40"),
        (time(19, 40), time(20, 30), "19:40 / 20:30"),
        (time(20, 30), time(21, 20), "20:30 / 21:20"),
    ]

    # Mapa de alocações existentes para esta turma
    aloca_qs = AlocacaoHorarioTurma.objects.filter(turma=turma).select_related('professor', 'professor_2')
    alocs_dict = {}
    for al in aloca_qs:
        key = (al.dia_semana, al.hora_inicio.strftime("%H:%M"))
        alocs_dict[key] = al

    # Construção da matriz da grade (exibe apenas os horários com expediente da escola)
    grid = []
    for inicio, fim, label_horario in SLOTS:
        row_cells = []
        tem_horario_aberto = False
        for dia_code, dia_nome, func_dia, abert, fech in DIAS_MAP:
            is_fechada = not func_dia or (inicio < abert or fim > fech)
            if not is_fechada:
                tem_horario_aberto = True
            aloc = alocs_dict.get((dia_code, inicio.strftime("%H:%M")))

            prof_nome = ''
            disp_nome1 = ''
            disp_nome2 = ''
            tem_mult1 = False
            tem_mult2 = False
            mat_num1 = ''
            mat_num2 = ''
            v1 = 1
            v2 = 1

            if aloc:
                v1 = getattr(aloc, 'vinculo_matricula_1', 1) or 1
                v2 = getattr(aloc, 'vinculo_matricula_2', 1) or 1

                if aloc.professor:
                    disp_nome1 = aloc.professor.nome_curto
                    tem_mult1 = aloc.professor.tem_multiplos_vinculos_na_escola
                    mat_num1 = aloc.professor.matricula_acumulacao if (v1 == 2 and aloc.professor.matricula_acumulacao) else aloc.professor.matricula

                if aloc.professor_2:
                    disp_nome2 = aloc.professor_2.nome_curto
                    tem_mult2 = aloc.professor_2.tem_multiplos_vinculos_na_escola
                    mat_num2 = aloc.professor_2.matricula_acumulacao if (v2 == 2 and aloc.professor_2.matricula_acumulacao) else aloc.professor_2.matricula

                if aloc.rotulo_exibicao:
                    prof_nome = aloc.rotulo_exibicao
                else:
                    prof_nome = aloc.rotulo_completo_com_matricula

            prof_id_val = ''
            if aloc and aloc.professor:
                prof_id_val = f"{aloc.professor.pk}:{v1}"

            prof2_id_val = ''
            if aloc and aloc.professor_2:
                prof2_id_val = f"{aloc.professor_2.pk}:{v2}"

            row_cells.append({
                'dia_code': dia_code,
                'dia_nome': dia_nome,
                'hora_inicio': inicio.strftime("%H:%M"),
                'hora_fim': fim.strftime("%H:%M"),
                'is_fechada': is_fechada,
                'alocacao': aloc,
                'professor_nome': prof_nome,
                'display_name_1': disp_nome1,
                'display_name_2': disp_nome2,
                'tem_multiplos_1': tem_mult1,
                'tem_multiplos_2': tem_mult2,
                'matricula_num_1': mat_num1,
                'matricula_num_2': mat_num2,
                'prof_id': prof_id_val,
                'prof2_id': prof2_id_val,
                'vinculo1': v1,
                'vinculo2': v2,
            })
        
        # Só exibe a linha no quadro se houver funcionamento em pelo menos 1 dia
        if tem_horario_aberto:
            grid.append({
                'label_horario': label_horario,
                'hora_inicio': inicio.strftime("%H:%M"),
                'hora_fim': fim.strftime("%H:%M"),
                'cells': row_cells
            })

    from django.db.models import Q
    all_active_profs = Professor.objects.filter(ativo=True).order_by('nome_completo')
    profs_administrativos = [p for p in all_active_profs if p.is_desviado_administrativo]

    def _disciplina_corresponde_a_turma(turma_nome, disc_prof):
        if not turma_nome or not disc_prof:
            return False
        t = turma_nome.lower()
        p = disc_prof.lower()
        if p in t or t in p:
            return True
        areas_map = {
            'linguagens': ['portugu', 'ingl', 'espanh', 'art', 'físic', 'lingua', 'língua', 'letras', 'literat', 'redação'],
            'natureza': ['biolog', 'físic', 'químic', 'ciênci'],
            'ciências da natureza': ['biolog', 'físic', 'químic', 'ciênci'],
            'matemática': ['matemát', 'álgebra', 'geometria'],
            'humanas': ['histór', 'geograf', 'filosof', 'sociolog'],
            'ciências humanas': ['histór', 'geograf', 'filosof', 'sociolog'],
        }
        for area_k, termos in areas_map.items():
            if area_k in t and any(termo in p for termo in termos):
                return True
        return any(w in t for w in p.split() if len(w) > 3)

    disc_nome = (turma.disciplina_nome or '').lower()

    profs_da_disciplina = []
    outros_profs = []
    for p in all_active_profs:
        itens_prof = []
        tem_2_mat = bool(p.matricula_acumulacao)

        # 1ª Matrícula: só entra na grade se estiver em sala de aula
        if p.mat1_em_sala:
            p_disc1 = (p.disciplina_ingresso or p.cargo or 'Docente')
            is_disc1 = _disciplina_corresponde_a_turma(disc_nome, p_disc1)

            if tem_2_mat:
                itens_prof.append(({
                    'val': f"{p.pk}:1",
                    'prof_id': p.pk,
                    'vinculo': 1,
                    'tem_mult': True,
                    'mat1': p.matricula,
                    'mat2': p.matricula_acumulacao,
                    'disc1': p_disc1,
                    'disc2': p.disciplina_ingresso_acumulacao or p.cargo_acumulacao or p_disc1,
                    'nome_completo': f"{p.nome_completo} [1ª Matrícula: {p.matricula}]",
                    'nome_curto': f"{p.nome_curto} (Mat. 1)",
                    'cargo_disc': f"{p_disc1} — 1ª Matrícula",
                    'mat_label': '1ª Mat.',
                }, is_disc1))
            else:
                itens_prof.append(({
                    'val': f"{p.pk}:1",
                    'prof_id': p.pk,
                    'vinculo': 1,
                    'tem_mult': False,
                    'mat1': p.matricula,
                    'mat2': '',
                    'disc1': p_disc1,
                    'disc2': '',
                    'nome_completo': f"{p.nome_completo} (Matrícula: {p.matricula})",
                    'nome_curto': p.nome_curto,
                    'cargo_disc': p_disc1,
                    'mat_label': '',
                }, is_disc1))

        # 2ª Matrícula: se tiver 2ª matrícula e não estiver em desvio
        if tem_2_mat and (not p.mat2_em_desvio):
            mat2_disc_str = p.disciplina_ingresso_acumulacao or p.cargo_acumulacao or p.disciplina_ingresso or 'Docente'
            is_disc2 = _disciplina_corresponde_a_turma(disc_nome, mat2_disc_str)

            itens_prof.append(({
                'val': f"{p.pk}:2",
                'prof_id': p.pk,
                'vinculo': 2,
                'tem_mult': True,
                'mat1': p.matricula,
                'mat2': p.matricula_acumulacao,
                'disc1': p.disciplina_ingresso or p.cargo or 'Docente',
                'disc2': mat2_disc_str,
                'nome_completo': f"{p.nome_completo} [2ª Matrícula: {p.matricula_acumulacao}]",
                'nome_curto': f"{p.nome_curto} (Mat. 2)",
                'cargo_disc': f"{mat2_disc_str} — 2ª Matrícula",
                'mat_label': '2ª Mat.',
            }, is_disc2))

        for item, is_disc in itens_prof:
            if is_disc:
                profs_da_disciplina.append(item)
            else:
                outros_profs.append(item)

    return render(request, 'professores/quadro_horarios_grade.html', {
        'turma': turma,
        'config': config,
        'unidade': unidade,
        'dias_map': DIAS_MAP,
        'grid': grid,
        'professores': all_active_profs,
        'profs_da_disciplina': profs_da_disciplina,
        'outros_profs': outros_profs,
        'profs_administrativos': profs_administrativos,
        'pode_editar': request.user.perfil == 'diretor' or request.user.is_superuser,
        'is_diretor': request.user.perfil == 'diretor' or request.user.is_superuser,
    })


@diretor_required
@never_cache
def view_salvar_alocacao_slot(request, pk):
    """Salva ou remove a alocação de professor(es) em um slot da grade."""
    turma = get_object_or_404(TurmaComponente, pk=pk)
    if request.method == 'POST':
        action = request.POST.get('action')
        
        # Ação atômica de mover slot no Tabuleiro de Xadrez (Drag & Drop)
        if action == 'mover_slot':
            origem_dia = request.POST.get('origem_dia')
            origem_hora = request.POST.get('origem_hora')
            destino_dia = request.POST.get('destino_dia')
            destino_hora = request.POST.get('destino_hora')
            
            if not origem_dia or not origem_hora or not destino_dia or not destino_hora:
                return JsonResponse({'success': False, 'error': 'Parâmetros de movimentação inválidos.'}, status=400)
            
            aloc_origem = AlocacaoHorarioTurma.objects.filter(
                turma=turma, dia_semana=origem_dia, hora_inicio=origem_hora
            ).first()
            
            if not aloc_origem:
                return JsonResponse({'success': False, 'error': 'Horário de origem não encontrado.'}, status=404)
            
            # Se o destino já tiver alocação nesta turma, remove ou substitui
            AlocacaoHorarioTurma.objects.filter(
                turma=turma, dia_semana=destino_dia, hora_inicio=destino_hora
            ).delete()
            
            aloc_origem.dia_semana = destino_dia
            aloc_origem.hora_inicio = destino_hora
            aloc_origem.hora_fim = destino_hora
            aloc_origem.save()
            
            return JsonResponse({
                'success': True,
                'message': 'Horário movido com sucesso!',
                'tempos_alocados': turma.tempos_alocados,
                'tempos_requeridos': turma.tempos_requeridos,
                'status_display': turma.status_display,
                'status_ok': turma.status_ok,
                'professores_nomes': turma.professores_alocados_nomes,
            })

        dia_semana = request.POST.get('dia_semana')
        hora_inicio_str = request.POST.get('hora_inicio')
        hora_fim_str = request.POST.get('hora_fim')
        professor_id = request.POST.get('professor_id')
        professor_2_id = request.POST.get('professor_2_id')
        rotulo_exibicao = request.POST.get('rotulo_exibicao', '').strip()

        if not dia_semana or not hora_inicio_str:
            return JsonResponse({'success': False, 'error': 'Parâmetros inválidos.'}, status=400)

        # Se nenhum professor for selecionado (ou ambos limpos)
        if (not professor_id or professor_id == 'limpar') and (not professor_2_id or professor_2_id == 'limpar'):
            AlocacaoHorarioTurma.objects.filter(
                turma=turma, dia_semana=dia_semana, hora_inicio=hora_inicio_str
            ).delete()
            msg = 'Horário liberado.'
        else:
            existente = AlocacaoHorarioTurma.objects.filter(
                turma=turma, dia_semana=dia_semana, hora_inicio=hora_inicio_str
            ).exists()

            if not existente and turma.tempos_alocados >= turma.tempos_requeridos:
                err_msg = f'Limite máximo de {turma.tempos_requeridos} tempos atingido para esta disciplina ({turma.codigo_abrev}).'
                if request.headers.get('x-requested-with') == 'XMLHttpRequest' or request.POST.get('format') == 'json':
                    return JsonResponse({'success': False, 'error': err_msg}, status=400)
                messages.error(request, err_msg)
                return redirect('grade_turma', pk=turma.pk)

            prof1 = None
            vinculo1 = 1
            if professor_id and professor_id != 'limpar':
                raw_p1 = str(professor_id)
                if ':' in raw_p1:
                    pid_str, vinc_str = raw_p1.split(':', 1)
                    prof1 = Professor.objects.filter(pk=pid_str).first()
                    vinculo1 = 2 if vinc_str == '2' else 1
                else:
                    prof1 = Professor.objects.filter(pk=raw_p1).first()
                
                v1_req = request.POST.get('vinculo_matricula_1')
                if v1_req in ['1', '2']:
                    vinculo1 = int(v1_req)

                if prof1 and vinculo1 == 2 and prof1.matricula_acumulacao and not prof1.acumulacao_nesta_escola:
                    prof1.acumulacao_nesta_escola = True
                    prof1.save(update_fields=['acumulacao_nesta_escola'])

            prof2 = None
            vinculo2 = 1
            if professor_2_id and professor_2_id != 'limpar':
                raw_p2 = str(professor_2_id)
                if ':' in raw_p2:
                    pid_str, vinc_str = raw_p2.split(':', 1)
                    prof2 = Professor.objects.filter(pk=pid_str).first()
                    vinculo2 = 2 if vinc_str == '2' else 1
                else:
                    prof2 = Professor.objects.filter(pk=raw_p2).first()
                
                v2_req = request.POST.get('vinculo_matricula_2')
                if v2_req in ['1', '2']:
                    vinculo2 = int(v2_req)

                if prof2 and vinculo2 == 2 and prof2.matricula_acumulacao and not prof2.acumulacao_nesta_escola:
                    prof2.acumulacao_nesta_escola = True
                    prof2.save(update_fields=['acumulacao_nesta_escola'])

            if not rotulo_exibicao:
                parts = []
                if prof1:
                    suffix1 = f' (Mat. {vinculo1})' if bool(prof1.matricula_acumulacao) else ''
                    parts.append(f'{prof1.nome_curto.upper()}{suffix1}')
                if prof2:
                    suffix2 = f' (Mat. {vinculo2})' if bool(prof2.matricula_acumulacao) else ''
                    parts.append(f'{prof2.nome_curto.upper()}{suffix2}')
                rotulo = ' / '.join(parts)
            else:
                rotulo = rotulo_exibicao

            aloc, _ = AlocacaoHorarioTurma.objects.update_or_create(
                turma=turma,
                dia_semana=dia_semana,
                hora_inicio=hora_inicio_str,
                defaults={
                    'hora_fim': hora_fim_str or hora_inicio_str,
                    'professor': prof1,
                    'vinculo_matricula_1': vinculo1,
                    'professor_2': prof2,
                    'vinculo_matricula_2': vinculo2,
                    'rotulo_exibicao': rotulo
                }
            )
            msg = f'Professor(es) alocado(s): {rotulo}!'

        if request.headers.get('x-requested-with') == 'XMLHttpRequest' or request.POST.get('format') == 'json':
            aloc_obj = locals().get('aloc')
            tem_mult1 = bool(aloc_obj.professor and aloc_obj.professor.matricula_acumulacao) if aloc_obj else False
            tem_mult2 = bool(aloc_obj.professor_2 and aloc_obj.professor_2.matricula_acumulacao) if aloc_obj else False
            mat1_num = aloc_obj.professor.matricula_acumulacao if (aloc_obj and aloc_obj.professor and aloc_obj.vinculo_matricula_1 == 2 and aloc_obj.professor.matricula_acumulacao) else (aloc_obj.professor.matricula if (aloc_obj and aloc_obj.professor) else '')
            mat2_num = aloc_obj.professor_2.matricula_acumulacao if (aloc_obj and aloc_obj.professor_2 and aloc_obj.vinculo_matricula_2 == 2 and aloc_obj.professor_2.matricula_acumulacao) else (aloc_obj.professor_2.matricula if (aloc_obj and aloc_obj.professor_2) else '')
            return JsonResponse({
                'success': True,
                'message': msg,
                'tempos_alocados': turma.tempos_alocados,
                'tempos_requeridos': turma.tempos_requeridos,
                'status_display': turma.status_display,
                'status_ok': turma.status_ok,
                'professores_nomes': turma.professores_alocados_nomes,
                'aloc_id': aloc_obj.id if aloc_obj else None,
                'vinculo1': aloc_obj.vinculo_matricula_1 if aloc_obj else 1,
                'vinculo2': aloc_obj.vinculo_matricula_2 if aloc_obj else 1,
                'tem_multiplos_1': tem_mult1,
                'tem_multiplos_2': tem_mult2,
                'matricula_num_1': mat1_num,
                'matricula_num_2': mat2_num,
                'display_name_1': aloc_obj.professor.nome_curto if (aloc_obj and aloc_obj.professor) else '',
                'display_name_2': aloc_obj.professor_2.nome_curto if (aloc_obj and aloc_obj.professor_2) else '',
                'rotulo': aloc_obj.rotulo_exibicao if aloc_obj else '',
            })

        messages.success(request, msg)
        return redirect('grade_turma', pk=turma.pk)

    return redirect('grade_turma', pk=turma.pk)


@diretor_required
def view_excluir_turma(request, pk):
    """Exclui uma Turma/Componente e suas alocações."""
    turma = get_object_or_404(TurmaComponente, pk=pk)
    unidade_pk = turma.configuracao.unidade.pk if turma.configuracao.unidade else ''
    ano = turma.configuracao.ano_letivo
    cod = turma.codigo_turma

    if request.method == 'POST':
        turma.delete()
        messages.success(request, f'Turma/Componente "{cod}" removida com sucesso.')

    return redirect(f'/professores/horarios/quadro/?unidade={unidade_pk}&ano={ano}')
