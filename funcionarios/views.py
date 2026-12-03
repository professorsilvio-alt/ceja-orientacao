"""Views do app funcionarios"""
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.views.decorators.csrf import csrf_exempt
from usuarios.views import diretor_required, verificar_primeiro_acesso
from .models import FuncionarioAdministrativo, FuncionarioTerceirizado
from .forms import FuncionarioAdmForm, FuncionarioTercForm


# ── Administrativos ────────────────────────────────────────

@login_required
@verificar_primeiro_acesso
def view_listar_administrativos(request):
    import re
    from django.db.models import Q
    from .models import recalcular_classificacao_administrativos
    recalcular_classificacao_administrativos()

    status_filtro = request.GET.get('status', 'ativos')
    q = request.GET.get('q', '').strip()
    cpf_limpo = re.sub(r'\D', '', q)

    total_ativos = FuncionarioAdministrativo.objects.filter(ativo=True).count()
    total_inativos = FuncionarioAdministrativo.objects.filter(ativo=False).count()
    total_geral = FuncionarioAdministrativo.objects.count()

    if status_filtro == 'inativos':
        funcionarios = FuncionarioAdministrativo.objects.filter(ativo=False).order_by('nome_completo')
    elif status_filtro == 'todos':
        funcionarios = FuncionarioAdministrativo.objects.all().order_by('classificacao', 'nome_completo')
    else:
        # Padrão: ativos na escola
        funcionarios = FuncionarioAdministrativo.objects.filter(ativo=True).order_by('classificacao', 'nome_completo')

    if q:
        query_filter = Q(nome_completo__icontains=q) | \
                       Q(matricula__icontains=q) | \
                       Q(matricula_acumulacao__icontains=q) | \
                       Q(id_vinculo__icontains=q) | \
                       Q(id_vinculo_acumulacao__icontains=q) | \
                       Q(cargo__icontains=q) | \
                       Q(funcao_atual__icontains=q) | \
                       Q(disciplina_ingresso__icontains=q)
        if cpf_limpo:
            query_filter |= Q(cpf__icontains=cpf_limpo)
        funcionarios = funcionarios.filter(query_filter)

    return render(request, 'funcionarios/listar_adm.html', {
        'funcionarios': funcionarios,
        'status_filtro': status_filtro,
        'query': q,
        'total_ativos': total_ativos,
        'total_inativos': total_inativos,
        'total_geral': total_geral,
        'total': funcionarios.count(),
        'tipo': 'Funcionários Administrativos',
    })


@diretor_required
def view_criar_administrativo(request):
    form = FuncionarioAdmForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        func = form.save()
        messages.success(request, f'{func.nome_completo} cadastrado com sucesso.')
        return redirect('detalhe_administrativo', pk=func.pk)
    return render(request, 'funcionarios/form_adm.html', {
        'form': form, 'titulo': 'Novo Funcionário Administrativo'
    })


@login_required
@verificar_primeiro_acesso
def view_detalhe_administrativo(request, pk):
    func = get_object_or_404(FuncionarioAdministrativo, pk=pk)

    from django.contrib.contenttypes.models import ContentType
    from professores.models import DocumentoServidor, OcorrenciaFolgaServidor, AnotacaoServidor
    ct = ContentType.objects.get_for_model(FuncionarioAdministrativo)

    documentos = DocumentoServidor.objects.filter(content_type=ct, object_id=func.pk)
    folgas = OcorrenciaFolgaServidor.objects.filter(content_type=ct, object_id=func.pk)
    anotacoes = AnotacaoServidor.objects.filter(content_type=ct, object_id=func.pk)

    total_creditos = sum(f.dias for f in folgas if f.tipo == 'credito')
    total_usufruidos = sum(f.dias for f in folgas if f.tipo == 'usufruido')
    saldo_folgas = total_creditos - total_usufruidos

    return render(request, 'funcionarios/detalhe_adm.html', {
        'funcionario': func,
        'documentos': documentos,
        'folgas': folgas,
        'anotacoes': anotacoes,
        'saldo_folgas': saldo_folgas,
        'total_creditos': total_creditos,
        'total_usufruidos': total_usufruidos,
        'tipo_servidor': 'adm',
    })


@diretor_required
def view_editar_administrativo(request, pk):
    func = get_object_or_404(FuncionarioAdministrativo, pk=pk)
    form = FuncionarioAdmForm(request.POST or None, request.FILES or None, instance=func)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Dados atualizados com sucesso.')
        return redirect('detalhe_administrativo', pk=func.pk)
    return render(request, 'funcionarios/form_adm.html', {
        'form': form, 'titulo': f'Editar: {func.nome_completo}'
    })


# ── Terceirizados ──────────────────────────────────────────

@login_required
@verificar_primeiro_acesso
def view_listar_terceirizados(request):
    import re
    from django.db.models import Q
    status_filtro = request.GET.get('status', 'ativos')
    q = request.GET.get('q', '').strip()
    cpf_limpo = re.sub(r'\D', '', q)

    total_ativos = FuncionarioTerceirizado.objects.filter(ativo=True).count()
    total_inativos = FuncionarioTerceirizado.objects.filter(ativo=False).count()
    total_geral = FuncionarioTerceirizado.objects.count()

    if status_filtro == 'inativos':
        funcionarios = FuncionarioTerceirizado.objects.filter(ativo=False).order_by('nome_completo')
    elif status_filtro == 'todos':
        funcionarios = FuncionarioTerceirizado.objects.all().order_by('nome_completo')
    else:
        # Padrão: ativos na escola
        funcionarios = FuncionarioTerceirizado.objects.filter(ativo=True).order_by('nome_completo')

    if q:
        query_filter = Q(nome_completo__icontains=q) | \
                       Q(codigo_terceirizado__icontains=q) | \
                       Q(cargo_funcao__icontains=q) | \
                       Q(empresa_contratante__icontains=q) | \
                       Q(rg__icontains=q)
        if cpf_limpo:
            query_filter |= Q(cpf__icontains=cpf_limpo)
        funcionarios = funcionarios.filter(query_filter)

    return render(request, 'funcionarios/listar_terc.html', {
        'funcionarios': funcionarios,
        'status_filtro': status_filtro,
        'query': q,
        'total_ativos': total_ativos,
        'total_inativos': total_inativos,
        'total_geral': total_geral,
        'total': funcionarios.count(),
        'tipo': 'Funcionários Terceirizados',
    })


@diretor_required
def view_criar_terceirizado(request):
    form = FuncionarioTercForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        func = form.save()
        messages.success(request, f'{func.nome_completo} cadastrado com sucesso.')
        return redirect('detalhe_terceirizado', pk=func.pk)
    return render(request, 'funcionarios/form_terc.html', {
        'form': form, 'titulo': 'Novo Funcionário Terceirizado'
    })


@login_required
@verificar_primeiro_acesso
def view_detalhe_terceirizado(request, pk):
    func = get_object_or_404(FuncionarioTerceirizado, pk=pk)

    from django.contrib.contenttypes.models import ContentType
    from professores.models import DocumentoServidor, OcorrenciaFolgaServidor, AnotacaoServidor
    ct = ContentType.objects.get_for_model(FuncionarioTerceirizado)

    documentos = DocumentoServidor.objects.filter(content_type=ct, object_id=func.pk)
    folgas = OcorrenciaFolgaServidor.objects.filter(content_type=ct, object_id=func.pk)
    anotacoes = AnotacaoServidor.objects.filter(content_type=ct, object_id=func.pk)

    total_creditos = sum(f.dias for f in folgas if f.tipo == 'credito')
    total_usufruidos = sum(f.dias for f in folgas if f.tipo == 'usufruido')
    saldo_folgas = total_creditos - total_usufruidos

    return render(request, 'funcionarios/detalhe_terc.html', {
        'funcionario': func,
        'documentos': documentos,
        'folgas': folgas,
        'anotacoes': anotacoes,
        'saldo_folgas': saldo_folgas,
        'total_creditos': total_creditos,
        'total_usufruidos': total_usufruidos,
        'tipo_servidor': 'terc',
    })


@diretor_required
def view_editar_terceirizado(request, pk):
    func = get_object_or_404(FuncionarioTerceirizado, pk=pk)
    form = FuncionarioTercForm(request.POST or None, request.FILES or None, instance=func)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, f'Dados de {func.nome_completo} atualizados com sucesso.')
        return redirect('detalhe_terceirizado', pk=func.pk)
    return render(request, 'funcionarios/form_terc.html', {
        'form': form, 'titulo': f'Editar: {func.nome_completo}'
    })


# ── Controle de Ponto (Terceirizados) ──────────────────────────
import base64
import uuid
from django.core.files.base import ContentFile
from django.http import JsonResponse
from django.utils import timezone
from .models import FuncionarioAdministrativo, FuncionarioTerceirizado, RegistroPontoTerceirizado
from .utils import enviar_email_confirmacao_ponto


def view_terminal_ponto(request):
    """Interface do Terminal para bater ponto (Totem / Computador da escola)."""
    terceirizados = FuncionarioTerceirizado.objects.filter(ativo=True).only(
        'id', 'nome_completo', 'empresa_contratante', 'cargo_funcao'
    ).order_by('nome_completo')
    return render(request, 'funcionarios/bater_ponto.html', {
        'terceirizados': terceirizados,
        'agora': timezone.now(),
    })


def _json_cors_response(data, status=200):
    response = JsonResponse(data, status=status)
    response["Access-Control-Allow-Origin"] = "*"
    response["Access-Control-Allow-Methods"] = "POST, GET, OPTIONS"
    response["Access-Control-Allow-Headers"] = "*"
    return response


@csrf_exempt
def api_registrar_ponto(request):
    """API Endpoint para validação de PIN, foto da webcam e salvamento da batida de ponto."""
    if request.method == 'OPTIONS':
        return _json_cors_response({'success': True})

    if request.method != 'POST':
        return _json_cors_response({'success': False, 'error': 'Método não permitido.'}, status=405)

    funcionario_id = request.POST.get('funcionario_id')
    pin = request.POST.get('pin', '').strip()
    tipo = request.POST.get('tipo', '').strip()
    foto_base64 = request.POST.get('foto_base64', '').strip()

    if not pin or not tipo:
        return _json_cors_response({'success': False, 'error': 'Digite a sua senha (PIN) e selecione a opção de batida.'})

    func = None
    if funcionario_id:
        try:
            func = FuncionarioTerceirizado.objects.get(pk=funcionario_id, ativo=True)
        except (FuncionarioTerceirizado.DoesNotExist, ValueError):
            func = None

    if not func:
        # Busca automática pelo PIN caso funcionario_id esteja ausente ou nulo
        terceirizados = FuncionarioTerceirizado.objects.filter(ativo=True).only(
            'id', 'nome_completo', 'cargo_funcao', 'empresa_contratante', 'senha_ponto', 'email'
        )
        for f in terceirizados:
            if f.senha_ponto and f.verificar_senha_ponto(pin):
                func = f
                break

    if not func:
        return _json_cors_response({'success': False, 'error': 'Funcionário não encontrado ou PIN incorreto.'})

    if not func.senha_ponto or not func.verificar_senha_ponto(pin):
        return _json_cors_response({'success': False, 'error': 'Senha / PIN incorreto.'})

    tipos_validos = dict(RegistroPontoTerceirizado.TIPO_PONTO_CHOICES)
    if tipo not in tipos_validos:
        return _json_cors_response({'success': False, 'error': 'Tipo de batida de ponto inválido.'})

    # Bloqueia registros duplicados do mesmo tipo no mesmo dia para o funcionário
    hoje = timezone.localtime(timezone.now()).date()
    registro_existente = RegistroPontoTerceirizado.objects.filter(
        funcionario=func,
        tipo=tipo,
        data_hora__date=hoje
    ).first()

    if registro_existente:
        horario_str = timezone.localtime(registro_existente.data_hora).strftime("%H:%M:%S")
        tipo_display = registro_existente.get_tipo_display()
        return _json_cors_response({
            'success': False,
            'error': f'Você já registrou {tipo_display} hoje às {horario_str}. Cada tipo de ponto só é permitido uma vez ao dia.'
        })

    # Instancia o registro de ponto
    registro = RegistroPontoTerceirizado(
        funcionario=func,
        tipo=tipo,
        data_hora=timezone.now(),
        ip_origem=request.META.get('REMOTE_ADDR')
    )

    # Processa a foto enviada em base64 da webcam
    if foto_base64 and 'base64,' in foto_base64:
        try:
            format, imgstr = foto_base64.split(';base64,')
            ext = format.split('/')[-1] if '/' in format else 'jpg'
            filename = f"ponto_{func.pk}_{uuid.uuid4().hex[:8]}.{ext}"
            file_data = ContentFile(base64.b64decode(imgstr), name=filename)
            registro.foto = file_data
        except Exception as e:
            print(f"[Ponto API] Erro ao decodificar foto: {e}")

    registro.save()

    # Dispara o envio de e-mail assíncrono (sem travar a resposta se o envio falhar)
    try:
        enviar_email_confirmacao_ponto(registro)
    except Exception as e:
        print(f"[Ponto API] Aviso no envio de e-mail de confirmação: {e}")

    return _json_cors_response({
        'success': True,
        'message': 'Ponto registrado com sucesso!',
        'funcionario': func.nome_completo,
        'tipo': registro.get_tipo_display(),
        'data_hora': timezone.localtime(registro.data_hora).strftime('%d/%m/%Y às %H:%M:%S'),
        'email_destinatario': func.email or 'Nenhum e-mail cadastrado'
    })


@csrf_exempt
def api_listar_terceirizados_totem(request):
    """API Endpoint para listar terceirizados ativos no Totem de autoatendimento."""
    if request.method == 'OPTIONS':
        return _json_cors_response({'success': True})

    terceirizados = FuncionarioTerceirizado.objects.filter(ativo=True).order_by('nome_completo')
    data = [{
        'id': f.pk,
        'nome': f.nome_completo,
        'cargo': f.cargo_funcao,
        'empresa': f.empresa_contratante,
        'tem_pin': bool(f.senha_ponto)
    } for f in terceirizados]
    return _json_cors_response({'success': True, 'terceirizados': data})


@csrf_exempt
def api_validar_pin(request):
    """
    API Endpoint para validação do PIN do funcionário no Totem.
    Identifica automaticamente o funcionário correspondente ao PIN digitado.
    """
    if request.method == 'OPTIONS':
        return _json_cors_response({'success': True})

    if request.method != 'POST':
        return _json_cors_response({'success': False, 'error': 'Método não permitido.'}, status=405)

    func_id = request.POST.get('funcionario_id')
    pin = request.POST.get('pin', '').strip()

    if not pin:
        return _json_cors_response({'success': False, 'error': 'Por favor, digite a sua senha de ponto (PIN).'})

    # Se um funcionário específico for informado
    if func_id:
        try:
            func = FuncionarioTerceirizado.objects.get(pk=func_id, ativo=True)
            if func.senha_ponto and func.verificar_senha_ponto(pin):
                return _json_cors_response({
                    'success': True,
                    'funcionario_id': func.pk,
                    'nome': func.nome_completo,
                    'cargo': func.cargo_funcao,
                    'empresa': func.empresa_contratante
                })
            else:
                return _json_cors_response({'success': False, 'error': 'PIN incorreto. Tente novamente.'})
        except FuncionarioTerceirizado.DoesNotExist:
            return _json_cors_response({'success': False, 'error': 'Funcionário não encontrado.'})

    # Busca automática pelo PIN entre todos os terceirizados ativos
    terceirizados = FuncionarioTerceirizado.objects.filter(ativo=True).only(
        'id', 'nome_completo', 'cargo_funcao', 'empresa_contratante', 'senha_ponto'
    )
    funcionario_encontrado = None

    for func in terceirizados:
        if func.senha_ponto and func.verificar_senha_ponto(pin):
            funcionario_encontrado = func
            break

    if funcionario_encontrado:
        return _json_cors_response({
            'success': True,
            'funcionario_id': funcionario_encontrado.pk,
            'nome': funcionario_encontrado.nome_completo,
            'cargo': funcionario_encontrado.cargo_funcao,
            'empresa': funcionario_encontrado.empresa_contratante
        })

    return _json_cors_response({'success': False, 'error': 'PIN incorreto ou não cadastrado. Tente novamente.'})


@login_required
@verificar_primeiro_acesso
def view_espelho_ponto(request):
    """Painel do RH para visualização do espelho de ponto dos terceirizados."""
    registros = RegistroPontoTerceirizado.objects.select_related('funcionario').order_by('-data_hora')
    terceirizados = FuncionarioTerceirizado.objects.filter(ativo=True).only(
        'id', 'nome_completo', 'empresa_contratante'
    ).order_by('nome_completo')

    # Filtros
    funcionario_id = request.GET.get('funcionario')
    tipo = request.GET.get('tipo')
    data_inicio = request.GET.get('data_inicio')
    data_fim = request.GET.get('data_fim')

    if funcionario_id:
        registros = registros.filter(funcionario_id=funcionario_id)
    if tipo:
        registros = registros.filter(tipo=tipo)
    if data_inicio:
        registros = registros.filter(data_hora__date__gte=data_inicio)
    if data_fim:
        registros = registros.filter(data_hora__date__lte=data_fim)

    hoje = timezone.now().date()
    total_hoje = RegistroPontoTerceirizado.objects.filter(data_hora__date=hoje).count()

    return render(request, 'funcionarios/espelho_ponto.html', {
        'registros': registros[:100],  # Limita as 100 mais recentes para máxima velocidade
        'terceirizados': terceirizados,
        'total_hoje': total_hoje,
        'funcionario_selecionado': funcionario_id,
        'tipo_selecionado': tipo,
        'data_inicio': data_inicio,
        'data_fim': data_fim,
    })


@diretor_required
def view_gerenciar_senhas_ponto(request):
    """Interface para o RH cadastrar ou redefinir senhas/PINs dos funcionários terceirizados."""
    if request.method == 'POST':
        func_id = request.POST.get('funcionario_id')
        nova_senha = request.POST.get('nova_senha', '').strip()

        if func_id and nova_senha:
            func = get_object_or_404(FuncionarioTerceirizado, pk=func_id)
            func.definir_senha_ponto(nova_senha)
            func.save()
            messages.success(request, f'Senha de ponto do funcionário {func.nome_completo} atualizada com sucesso.')
        else:
            messages.error(request, 'Informe o funcionário e a nova senha/PIN.')
        return redirect('gerenciar_senhas_ponto')

    terceirizados = FuncionarioTerceirizado.objects.filter(ativo=True).order_by('nome_completo')
    return render(request, 'funcionarios/gerenciar_senhas.html', {
        'terceirizados': terceirizados,
    })


import calendar
import datetime

@login_required
@verificar_primeiro_acesso
def view_folha_ponto_kratus(request, pk=None):
    """
    Gera a Folha Individual de Ponto padronizada (Modelo Kratus) em formato de impressão.
    Pode gerar para um único funcionário terceirizado (se pk informado) ou em lote.
    """
    hoje = timezone.now().date()
    try:
        mes = int(request.GET.get('mes', 8 if hoje.year == 2026 and hoje.month == 8 else hoje.month))
    except ValueError:
        mes = hoje.month

    try:
        ano = int(request.GET.get('ano', hoje.year))
    except ValueError:
        ano = hoje.year

    if pk:
        funcionarios = FuncionarioTerceirizado.objects.filter(pk=pk)
    else:
        func_id = request.GET.get('funcionario')
        if func_id:
            funcionarios = FuncionarioTerceirizado.objects.filter(pk=func_id)
        else:
            funcionarios = FuncionarioTerceirizado.objects.filter(ativo=True).order_by('codigo_terceirizado', 'nome_completo')

    _, num_dias = calendar.monthrange(ano, mes)
    dias_semana_str = ['Seg', 'Ter', 'Qua', 'Qui', 'Sex', 'Sáb', 'Dom']

    # Intervalo do mês com margem de 1 dia para cobrir diferenças de fuso horário
    dt_inicio = datetime.datetime(ano, mes, 1, 0, 0, 0) - datetime.timedelta(days=1)
    if mes == 12:
        dt_fim = datetime.datetime(ano + 1, 1, 2, 23, 59, 59)
    else:
        dt_fim = datetime.datetime(ano, mes + 1, 2, 23, 59, 59)

    folhas = []
    for func in funcionarios:
        regs = RegistroPontoTerceirizado.objects.filter(
            funcionario=func,
            data_hora__gte=dt_inicio,
            data_hora__lte=dt_fim
        ).order_by('data_hora')

        # Agrupa registros no fuso horário local correto (America/Sao_Paulo)
        pontos_por_dia = {}
        for r in regs:
            dt_local = timezone.localtime(r.data_hora)
            if dt_local.year == ano and dt_local.month == mes:
                d_num = dt_local.day
                if d_num not in pontos_por_dia:
                    pontos_por_dia[d_num] = {}
                pontos_por_dia[d_num][r.tipo] = dt_local.strftime("%H:%M")

        dias_mes = []
        for dia in range(1, num_dias + 1):
            dt = datetime.date(ano, mes, dia)
            w = dt.weekday()
            is_sabado = (w == 5)
            is_domingo = (w == 6)

            ponto_map = pontos_por_dia.get(dia, {})

            dias_mes.append({
                'dia_str': f"{dia:02d}",
                'semana_str': dias_semana_str[w],
                'is_sabado': is_sabado,
                'is_domingo': is_domingo,
                'entrada': ponto_map.get('ENTRADA', ''),
                'almoco_saida': ponto_map.get('ALMOCO_SAIDA', ''),
                'almoco_retorno': ponto_map.get('ALMOCO_RETORNO', ''),
                'saida': ponto_map.get('SAIDA', ''),
            })

        folhas.append({
            'funcionario': func,
            'dias': dias_mes,
        })

    todos_terceirizados = FuncionarioTerceirizado.objects.filter(ativo=True).order_by('nome_completo')

    return render(request, 'funcionarios/folha_ponto_kratus.html', {
        'folhas': folhas,
        'mes': mes,
        'ano': ano,
        'periodo_str': f"{mes:02d}/{ano}",
        'pk_selecionado': pk or request.GET.get('funcionario', ''),
        'terceirizados': todos_terceirizados,
        'meses': [
            (1, 'Janeiro'), (2, 'Fevereiro'), (3, 'Março'), (4, 'Abril'),
            (5, 'Maio'), (6, 'Junho'), (7, 'Julho'), (8, 'Agosto'),
            (9, 'Setembro'), (10, 'Outubro'), (11, 'Novembro'), (12, 'Dezembro')
        ],
        'anos': range(hoje.year - 2, hoje.year + 3),
    })


@diretor_required
def view_editar_ponto_terceirizado(request, pk):
    """Permite ao diretor fazer ajustes manuais nos registros de ponto do terceirizado."""
    registro = get_object_or_404(RegistroPontoTerceirizado, pk=pk)
    if request.method == 'POST':
        data_hora_str = request.POST.get('data_hora')
        tipo = request.POST.get('tipo')
        observacao = request.POST.get('observacao', '').strip()

        if data_hora_str:
            from django.utils.dateparse import parse_datetime
            dt = parse_datetime(data_hora_str)
            if dt:
                if timezone.is_naive(dt):
                    dt = timezone.make_aware(dt)
                registro.data_hora = dt

        if tipo in dict(RegistroPontoTerceirizado.TIPO_PONTO_CHOICES):
            registro.tipo = tipo

        user_nome = getattr(request.user, 'nome_completo', None) or getattr(request.user, 'cpf', 'Direção')
        registro.observacao = observacao or f"Ajuste manual realizado por {user_nome}"
        registro.save()
        messages.success(request, f'Batida de ponto de {registro.funcionario.nome_curto} ajustada com sucesso!')

    return redirect(request.META.get('HTTP_REFERER', 'espelho_ponto'))


@diretor_required
def view_excluir_ponto_terceirizado(request, pk):
    """Permite ao diretor excluir uma batida de ponto duplicada ou incorreta."""
    registro = get_object_or_404(RegistroPontoTerceirizado, pk=pk)
    nome = registro.funcionario.nome_curto
    registro.delete()
    messages.success(request, f'Batida de ponto de {nome} excluída com sucesso.')
    return redirect(request.META.get('HTTP_REFERER', 'espelho_ponto'))


@diretor_required
def view_reenviar_email_ponto(request, pk):
    """Reenvia o e-mail de confirmação de batida de ponto para o funcionário."""
    registro = get_object_or_404(RegistroPontoTerceirizado, pk=pk)
    if not registro.funcionario.email:
        messages.error(request, f'O funcionário {registro.funcionario.nome_curto} não possui e-mail cadastrado.')
    else:
        sucesso = enviar_email_confirmacao_ponto(registro)
        if sucesso:
            messages.success(request, f'E-mail de confirmação reenviado para {registro.funcionario.email}.')
        else:
            messages.error(request, 'Falha ao enviar e-mail. Verifique se o e-mail está correto ou as configurações de SMTP.')

    return redirect(request.META.get('HTTP_REFERER', 'espelho_ponto'))


@diretor_required
def view_painel_banco_folgas(request):
    """
    Painel Centralizado de Consulta e Gestão do Banco de Horas e Folgas.
    Lista todos os funcionários (professores, administrativos e terceirizados),
    permitindo identificar diretamente devedores (saldo negativo), positivos e zerados.
    """
    from professores.models import Professor, OcorrenciaFolgaServidor
    from .models import FuncionarioAdministrativo, FuncionarioTerceirizado
    from django.contrib.contenttypes.models import ContentType
    from django.db.models import Q

    ct_prof = ContentType.objects.get_for_model(Professor)
    ct_adm = ContentType.objects.get_for_model(FuncionarioAdministrativo)
    ct_terc = ContentType.objects.get_for_model(FuncionarioTerceirizado)

    q = request.GET.get('q', '').strip()
    filtro_status = request.GET.get('status', 'todos').strip()
    filtro_tipo = request.GET.get('tipo', 'todos').strip()
    filtro_ordem = request.GET.get('ordem', 'devedores_primeiro').strip()

    # Coleta todas as ocorrências de folga agrupadas em memória para performance máxima
    folgas_all = OcorrenciaFolgaServidor.objects.all().order_by('-data_ocorrencia')
    mapa_folgas = {}
    for f in folgas_all:
        k = (f.content_type_id, f.object_id)
        if k not in mapa_folgas:
            mapa_folgas[k] = []
        mapa_folgas[k].append(f)

    lista_servidores = []

    # 1. Professores
    if filtro_tipo in ['todos', 'professor']:
        profs = Professor.objects.filter(ativo=True)
        if q:
            profs = profs.filter(Q(nome_completo__icontains=q) | Q(matricula__icontains=q) | Q(cpf__icontains=q))
        for p in profs:
            k = (ct_prof.id, p.pk)
            fs = mapa_folgas.get(k, [])
            saldos = OcorrenciaFolgaServidor.calcular_saldos_professor(fs)
            is_devedor = (saldos['saldo_dias'] < 0) or (saldos['saldo_min'] < 0)
            is_positivo = (not is_devedor) and ((saldos['saldo_dias'] > 0) or (saldos['saldo_min'] > 0))
            ult_data = fs[0].data_ocorrencia if fs else None
            lista_servidores.append({
                'pk': p.pk,
                'nome': p.nome_completo,
                'nome_curto': p.nome_curto,
                'tipo_categoria': 'professor',
                'tipo_label': 'Professor(a)',
                'tipo_badge': 'badge-cat-prof',
                'tipo_servidor_param': 'professor',
                'matricula': p.matricula,
                'matricula_2': p.matricula_acumulacao,
                'tem_duas_matriculas': p.tem_multiplos_vinculos_na_escola,
                'cargo': p.disciplina_ingresso or p.cargo or 'Docente',
                'creditos': saldos['cred_dias'],
                'usufruidos': saldos['usuf_dias'],
                'saldo': saldos['saldo_dias'],
                'tem_mov_dias': saldos['tem_mov_dias'],
                'cred_min': saldos['cred_min'],
                'usuf_min': saldos['usuf_min'],
                'saldo_min': saldos['saldo_min'],
                't_cred': saldos['t_cred'],
                't_usuf': saldos['t_usuf'],
                't_saldo': saldos['t_saldo'],
                'tem_mov_tempos': saldos['tem_mov_tempos'],
                'is_professor': True,
                'is_devedor': is_devedor,
                'is_positivo': is_positivo,
                'is_zerado': (not is_devedor and not is_positivo),
                'total_lancamentos': len(fs),
                'ultima_data': ult_data,
                'url_pasta': f"/professores/{p.pk}/",
            })

    # 2. Funcionários Administrativos
    if filtro_tipo in ['todos', 'administrativo']:
        adms = FuncionarioAdministrativo.objects.filter(ativo=True)
        if q:
            adms = adms.filter(Q(nome_completo__icontains=q) | Q(matricula__icontains=q) | Q(cpf__icontains=q))
        for a in adms:
            k = (ct_adm.id, a.pk)
            fs = mapa_folgas.get(k, [])
            cred = round(sum(float(x.dias) for x in fs if x.tipo == 'credito'), 1)
            usuf = round(sum(float(x.dias) for x in fs if x.tipo == 'usufruido'), 1)
            saldo = round(cred - usuf, 1)
            ult_data = fs[0].data_ocorrencia if fs else None
            lista_servidores.append({
                'pk': a.pk,
                'nome': a.nome_completo,
                'nome_curto': a.nome_curto if hasattr(a, 'nome_curto') else a.nome_completo.split()[0],
                'tipo_categoria': 'administrativo',
                'tipo_label': 'Administrativo',
                'tipo_badge': 'badge-cat-adm',
                'tipo_servidor_param': 'adm',
                'matricula': a.matricula,
                'matricula_2': a.matricula_acumulacao,
                'tem_duas_matriculas': bool(a.matricula_acumulacao),
                'cargo': a.funcao_atual or a.cargo or 'Administrativo',
                'creditos': cred,
                'usufruidos': usuf,
                'saldo': saldo,
                'tem_mov_dias': True,
                'cred_min': 0,
                'usuf_min': 0,
                'saldo_min': 0,
                't_cred': 0,
                't_usuf': 0,
                't_saldo': 0,
                'tem_mov_tempos': False,
                'is_professor': False,
                'is_devedor': saldo < 0,
                'is_positivo': saldo > 0,
                'is_zerado': saldo == 0,
                'total_lancamentos': len(fs),
                'ultima_data': ult_data,
                'url_pasta': f"/funcionarios/administrativos/{a.pk}/",
            })

    # 3. Funcionários Terceirizados
    if filtro_tipo in ['todos', 'terceirizado']:
        tercs = FuncionarioTerceirizado.objects.filter(ativo=True)
        if q:
            tercs = tercs.filter(Q(nome_completo__icontains=q) | Q(codigo_terceirizado__icontains=q) | Q(cpf__icontains=q))
        for t in tercs:
            k = (ct_terc.id, t.pk)
            fs = mapa_folgas.get(k, [])
            cred = round(sum(float(x.dias) for x in fs if x.tipo == 'credito'), 1)
            usuf = round(sum(float(x.dias) for x in fs if x.tipo == 'usufruido'), 1)
            saldo = round(cred - usuf, 1)
            ult_data = fs[0].data_ocorrencia if fs else None
            lista_servidores.append({
                'pk': t.pk,
                'nome': t.nome_completo,
                'nome_curto': t.nome_curto if hasattr(t, 'nome_curto') else t.nome_completo.split()[0],
                'tipo_categoria': 'terceirizado',
                'tipo_label': 'Terceirizado',
                'tipo_badge': 'badge-cat-terc',
                'tipo_servidor_param': 'terc',
                'matricula': t.codigo_terceirizado or t.cpf,
                'matricula_2': '',
                'tem_duas_matriculas': False,
                'cargo': t.cargo_funcao or 'Apoio Operacional',
                'creditos': cred,
                'usufruidos': usuf,
                'saldo': saldo,
                'tem_mov_dias': True,
                'cred_min': 0,
                'usuf_min': 0,
                'saldo_min': 0,
                't_cred': 0,
                't_usuf': 0,
                't_saldo': 0,
                'tem_mov_tempos': False,
                'is_professor': False,
                'is_devedor': saldo < 0,
                'is_positivo': saldo > 0,
                'is_zerado': saldo == 0,
                'total_lancamentos': len(fs),
                'ultima_data': ult_data,
                'url_pasta': f"/funcionarios/terceirizados/{t.pk}/",
            })

    # Métricas gerais da listagem (Dias e Tempos contabilizados separadamente)
    total_geral = len(lista_servidores)
    devedores_todos = [s for s in lista_servidores if s['is_devedor']]
    positivos_todos = [s for s in lista_servidores if s['is_positivo']]
    zerados_todos = [s for s in lista_servidores if s['is_zerado']]

    qtd_devedores = len(devedores_todos)
    dias_totais_devidos = round(sum(abs(s['saldo']) for s in lista_servidores if s['saldo'] < 0), 1)
    min_totais_devidos = sum(abs(s['saldo_min']) for s in lista_servidores if s['saldo_min'] < 0)
    tempos_totais_devidos = round(min_totais_devidos / 50.0, 1)
    if tempos_totais_devidos == int(tempos_totais_devidos):
        tempos_totais_devidos = int(tempos_totais_devidos)

    qtd_positivos = len(positivos_todos)
    dias_totais_credito = round(sum(s['saldo'] for s in lista_servidores if s['saldo'] > 0), 1)
    min_totais_credito = sum(s['saldo_min'] for s in lista_servidores if s['saldo_min'] > 0)
    tempos_totais_credito = round(min_totais_credito / 50.0, 1)
    if tempos_totais_credito == int(tempos_totais_credito):
        tempos_totais_credito = int(tempos_totais_credito)

    qtd_zerados = len(zerados_todos)

    # Aplicação do filtro de status
    if filtro_status == 'devedores':
        lista_servidores = devedores_todos
    elif filtro_status == 'positivos':
        lista_servidores = positivos_todos
    elif filtro_status == 'zerados':
        lista_servidores = zerados_todos
    elif filtro_status == 'com_movimentacao':
        lista_servidores = [s for s in lista_servidores if s['total_lancamentos'] > 0]

    # Ordenação
    if filtro_ordem == 'devedores_primeiro':
        lista_servidores.sort(key=lambda x: (0 if x['is_devedor'] else (2 if x['is_positivo'] else 1), x['saldo'], x['saldo_min'], x['nome']))
    elif filtro_ordem == 'positivos_primeiro':
        lista_servidores.sort(key=lambda x: (0 if x['is_positivo'] else (2 if x['is_devedor'] else 1), -x['saldo'], -x['saldo_min'], x['nome']))
    elif filtro_ordem == 'nome_asc':
        lista_servidores.sort(key=lambda x: x['nome'])
    elif filtro_ordem == 'movimentacao':
        lista_servidores.sort(key=lambda x: (x['total_lancamentos'] == 0, -(x['total_lancamentos']), x['nome']))

    return render(request, 'funcionarios/banco_folgas_geral.html', {
        'servidores': lista_servidores,
        'filtro_status': filtro_status,
        'filtro_tipo': filtro_tipo,
        'filtro_ordem': filtro_ordem,
        'q': q,
        'total_geral': total_geral,
        'qtd_devedores': qtd_devedores,
        'dias_totais_devidos': dias_totais_devidos,
        'tempos_totais_devidos': tempos_totais_devidos,
        'min_totais_devidos': min_totais_devidos,
        'qtd_positivos': qtd_positivos,
        'dias_totais_credito': dias_totais_credito,
        'tempos_totais_credito': tempos_totais_credito,
        'min_totais_credito': min_totais_credito,
        'qtd_zerados': qtd_zerados,
    })

