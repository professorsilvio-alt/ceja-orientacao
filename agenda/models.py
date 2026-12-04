"""
App: agenda
Modelos de:
  - RegistroPresenca: ausências, faltas e atrasos de professores/funcionários
  - ReservaAuditorio: agenda do auditório para oficinas, aulas e eventos
"""
from django.db import models
from django.utils import timezone
from django.contrib.auth import get_user_model

User = get_user_model()


TIPO_OCORRENCIA_CHOICES = [
    ('falta', 'Falta'),
    ('ausencia', 'Ausência justificada'),
    ('atraso', 'Atraso'),
    ('saida_antecipada', 'Saída antecipada'),
    ('compensacao', 'Compensação de horas (Crédito)'),
]

TIPO_FUNCIONARIO_CHOICES = [
    ('professor', 'Professor'),
    ('administrativo', 'Funcionário Administrativo'),
    ('terceirizado', 'Funcionário Terceirizado'),
]

TIPO_EVENTO_AUDITORIO_CHOICES = [
    ('oficina', 'Oficina'),
    ('aula', 'Aula'),
    ('evento', 'Evento / Palestra'),
    ('reuniao', 'Reunião'),
    ('outro', 'Outro'),
]

STATUS_RESERVA_CHOICES = [
    ('confirmada', 'Confirmada'),
    ('pendente', 'Pendente'),
    ('cancelada', 'Cancelada'),
    ('realizada', 'Realizada'),
]


class RegistroPresenca(models.Model):
    """
    Registro de ausências, faltas, atrasos e compensações de professores e funcionários.
    Cadastrado pela Direção.
    """

    # De qual tipo de funcionário
    tipo_funcionario = models.CharField(
        max_length=20, choices=TIPO_FUNCIONARIO_CHOICES, verbose_name='Tipo de funcionário'
    )

    # IDs dos modelos específicos (FK genérica manual para flexibilidade)
    professor_id = models.PositiveIntegerField(
        null=True, blank=True, verbose_name='Professor (ID)'
    )
    administrativo_id = models.PositiveIntegerField(
        null=True, blank=True, verbose_name='Funcionário Administrativo (ID)'
    )
    terceirizado_id = models.PositiveIntegerField(
        null=True, blank=True, verbose_name='Funcionário Terceirizado (ID)'
    )

    # Cache do nome (para facilitar exibição sem joins extras)
    nome_funcionario = models.CharField(
        max_length=200, verbose_name='Nome do funcionário',
        help_text='Preenchido automaticamente.'
    )

    # Dados da ocorrência
    data = models.DateField(verbose_name='Data da ocorrência')
    tipo = models.CharField(max_length=20, choices=TIPO_OCORRENCIA_CHOICES, verbose_name='Tipo')
    hora_chegada = models.TimeField(
        null=True, blank=True, verbose_name='Hora de chegada',
        help_text='Preencha apenas para atrasos.'
    )
    hora_saida = models.TimeField(
        null=True, blank=True, verbose_name='Hora de saída',
        help_text='Preencha apenas para saídas antecipadas.'
    )
    justificado = models.BooleanField(default=False, verbose_name='Justificado')
    motivo = models.CharField(max_length=200, blank=True, verbose_name='Motivo')
    observacoes = models.TextField(blank=True, verbose_name='Observações')

    # Integração com o Banco de Horas / Folgas
    lancar_banco_horas = models.BooleanField(
        default=True,
        verbose_name='Lançar no Banco de Horas / Folgas'
    )
    unidade_tempo = models.CharField(
        max_length=20, default='tempos',
        choices=[
            ('tempos', 'Tempos de Aula (50 min cada)'),
            ('minutos', 'Minutos Exatos'),
            ('horas', 'Horas Cheias'),
            ('dias', 'Dia(s) Inteiro(s)'),
        ],
        verbose_name='Unidade de Lançamento'
    )
    quantidade_tempo = models.DecimalField(
        max_digits=5, decimal_places=1, default=1.0,
        verbose_name='Quantidade de Tempo Informada'
    )
    minutos_total = models.IntegerField(
        default=50,
        verbose_name='Total de Minutos Computados'
    )
    dias_banco_horas = models.DecimalField(
        max_digits=4, decimal_places=1, default=0.5,
        verbose_name='Equivalente em Dias no Banco',
        help_text='Ex: 0.5 dia, 1.0 dia'
    )
    ocorrencia_folga = models.ForeignKey(
        'professores.OcorrenciaFolgaServidor',
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='registros_presenca',
        verbose_name='Lançamento no Banco de Horas'
    )

    # Quem registrou
    registrado_por = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True,
        related_name='registros_presenca', verbose_name='Registrado por'
    )
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Registro de Presença'
        verbose_name_plural = 'Registros de Presença'
        ordering = ['-data', '-criado_em']

    def __str__(self):
        return f'{self.data} — {self.nome_funcionario} — {self.get_tipo_display()}'

    def get_funcionario(self):
        """Retorna o objeto do funcionário conforme o tipo."""
        if self.tipo_funcionario == 'professor' and self.professor_id:
            from professores.models import Professor
            try:
                return Professor.objects.get(pk=self.professor_id)
            except Professor.DoesNotExist:
                pass
        elif self.tipo_funcionario == 'administrativo' and self.administrativo_id:
            from funcionarios.models import FuncionarioAdministrativo
            try:
                return FuncionarioAdministrativo.objects.get(pk=self.administrativo_id)
            except FuncionarioAdministrativo.DoesNotExist:
                pass
        elif self.tipo_funcionario == 'terceirizado' and self.terceirizado_id:
            from funcionarios.models import FuncionarioTerceirizado
            try:
                return FuncionarioTerceirizado.objects.get(pk=self.terceirizado_id)
            except FuncionarioTerceirizado.DoesNotExist:
                pass
        return None

    @property
    def badge_color(self):
        cores = {
            'falta': 'danger',
            'ausencia': 'warning',
            'atraso': 'info',
            'saida_antecipada': 'secondary',
            'compensacao': 'success',
        }
        return cores.get(self.tipo, 'secondary')

    def sincronizar_banco_horas(self):
        """
        Sincroniza automaticamente a ocorrência com o Banco de Horas (OcorrenciaFolgaServidor).
        - atraso, falta e saida_antecipada -> tipo 'usufruido' (débito / saída de horas)
        - compensacao -> tipo 'credito' (saldo positivo)
        Para professores: computa por minutos e tempos de aula (50 min cada).
        """
        if not self.lancar_banco_horas or self.tipo not in ('atraso', 'saida_antecipada', 'compensacao', 'falta', 'ausencia'):
            if self.ocorrencia_folga_id:
                folga = self.ocorrencia_folga
                self.ocorrencia_folga = None
                RegistroPresenca.objects.filter(pk=self.pk).update(ocorrencia_folga=None)
                if folga:
                    folga.delete()
            return

        func = self.get_funcionario()
        if not func:
            return

        from django.contrib.contenttypes.models import ContentType
        from professores.models import OcorrenciaFolgaServidor

        ct = ContentType.objects.get_for_model(func.__class__)
        is_prof = (self.tipo_funcionario == 'professor')

        if self.tipo == 'compensacao':
            tipo_folga = 'credito'
            prefixo = "Compensação de Horas"
        elif self.tipo == 'atraso':
            tipo_folga = 'usufruido'
            horario_str = f" (Chegada: {self.hora_chegada.strftime('%H:%M')})" if self.hora_chegada else ""
            prefixo = f"Atraso{horario_str}"
        elif self.tipo == 'saida_antecipada':
            tipo_folga = 'usufruido'
            horario_str = f" (Saída: {self.hora_saida.strftime('%H:%M')})" if self.hora_saida else ""
            prefixo = f"Saída Antecipada{horario_str}"
        elif self.tipo == 'falta':
            tipo_folga = 'usufruido'
            prefixo = "Falta"
        else: # ausencia
            tipo_folga = 'usufruido'
            prefixo = "Ausência"

        # Cálculo do tempo em minutos, tempos e dias
        qtd = float(self.quantidade_tempo or 1.0)
        unidade_reg = self.unidade_tempo or ('tempos' if is_prof else 'dias')

        if is_prof:
            if unidade_reg in ('dias', 'dia_inteiro'):
                unidade_reg = 'dias'
                dias_val = qtd
                tempos_val = 0
                minutos_val = 0
                d_str = f"{int(dias_val)}" if dias_val == int(dias_val) else f"{dias_val}"
                tempo_desc = f"{d_str} dia(s)"
            else:
                dias_val = 0
                if unidade_reg == 'tempos':
                    tempos_val = qtd
                    minutos_val = int(qtd * 50)
                elif unidade_reg == 'minutos':
                    minutos_val = int(qtd)
                    tempos_val = round(minutos_val / 50.0, 1)
                else:  # horas
                    minutos_val = int(qtd * 60)
                    tempos_val = round(minutos_val / 50.0, 1)

                t_desc = f"{int(tempos_val)} tempo(s)" if tempos_val == int(tempos_val) else f"{tempos_val} tempos"
                tempo_desc = f"{t_desc} ({minutos_val} min)"
        else:
            tempos_val = 0
            if unidade_reg == 'horas':
                minutos_val = int(qtd * 60)
                dias_val = round(qtd / 8.0, 1)
                tempo_desc = f"{qtd} hora(s)"
            elif unidade_reg == 'minutos':
                minutos_val = int(qtd)
                dias_val = round(minutos_val / 480.0, 1)
                tempo_desc = f"{minutos_val} min"
            else: # dias
                dias_val = self.dias_banco_horas if (self.dias_banco_horas and self.dias_banco_horas > 0) else qtd
                minutos_val = int(dias_val * 480)
                tempo_desc = f"{dias_val} dia(s)"

        motivo_texto = f"{prefixo} em {self.data.strftime('%d/%m/%Y')} — {tempo_desc}"
        if self.motivo:
            motivo_texto += f" ({self.motivo})"

        # Salva o total calculado no próprio registro de presença
        RegistroPresenca.objects.filter(pk=self.pk).update(
            minutos_total=minutos_val,
            dias_banco_horas=dias_val
        )

        dados_folga = {
            'content_type': ct,
            'object_id': func.pk,
            'tipo': tipo_folga,
            'unidade': unidade_reg,
            'dias': dias_val,
            'tempos_aula': tempos_val,
            'minutos': minutos_val,
            'motivo': motivo_texto,
            'data_ocorrencia': self.data,
            'observacoes': self.observacoes,
            'criado_por': self.registrado_por,
        }

        if self.ocorrencia_folga_id:
            try:
                folga = self.ocorrencia_folga
                for k, v in dados_folga.items():
                    setattr(folga, k, v)
                folga.save()
            except OcorrenciaFolgaServidor.DoesNotExist:
                folga = OcorrenciaFolgaServidor.objects.create(**dados_folga)
                self.ocorrencia_folga = folga
                RegistroPresenca.objects.filter(pk=self.pk).update(ocorrencia_folga=folga)
        else:
            folga = OcorrenciaFolgaServidor.objects.create(**dados_folga)
            self.ocorrencia_folga = folga
            RegistroPresenca.objects.filter(pk=self.pk).update(ocorrencia_folga=folga)

    def delete(self, *args, **kwargs):
        if self.ocorrencia_folga_id:
            try:
                self.ocorrencia_folga.delete()
            except Exception:
                pass
        super().delete(*args, **kwargs)


class ReservaAuditorio(models.Model):
    """
    Reserva do auditório para oficinas, aulas e eventos.
    """

    titulo = models.CharField(max_length=200, verbose_name='Título do evento')
    tipo = models.CharField(
        max_length=20, choices=TIPO_EVENTO_AUDITORIO_CHOICES, verbose_name='Tipo'
    )
    descricao = models.TextField(blank=True, verbose_name='Descrição / Detalhes')

    data = models.DateField(verbose_name='Data')
    hora_inicio = models.TimeField(verbose_name='Horário de início')
    hora_fim = models.TimeField(verbose_name='Horário de término')

    responsavel = models.CharField(
        max_length=200, verbose_name='Responsável pelo evento',
        help_text='Nome do professor ou organizador.'
    )
    turma_publico = models.CharField(
        max_length=200, blank=True, verbose_name='Turma / Público alvo'
    )
    capacidade_prevista = models.PositiveIntegerField(
        null=True, blank=True, verbose_name='Capacidade prevista (nº de pessoas)'
    )

    status = models.CharField(
        max_length=20, choices=STATUS_RESERVA_CHOICES,
        default='confirmada', verbose_name='Status'
    )
    observacoes = models.TextField(blank=True, verbose_name='Observações')

    criado_por = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True,
        related_name='reservas_auditorio', verbose_name='Criado por'
    )
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Reserva do Auditório'
        verbose_name_plural = 'Reservas do Auditório'
        ordering = ['data', 'hora_inicio']

    def __str__(self):
        return f'{self.data} {self.hora_inicio:%H:%M} — {self.titulo}'

    @property
    def badge_color(self):
        cores = {
            'oficina': 'primary',
            'aula': 'success',
            'evento': 'info',
            'reuniao': 'warning',
            'outro': 'secondary',
        }
        return cores.get(self.tipo, 'secondary')

    @property
    def duracao_minutos(self):
        from datetime import datetime, date
        inicio = datetime.combine(date.today(), self.hora_inicio)
        fim = datetime.combine(date.today(), self.hora_fim)
        return int((fim - inicio).total_seconds() / 60)


TIPO_AGENDA_ATENDIMENTO_CHOICES = [
    ('ausencia', 'Ausência / Sem Atendimento'),
    ('reposicao', 'Reposição de Atendimento'),
    ('alteracao', 'Alteração de Horário / Aviso'),
]


class AgendaAtendimentoProfessor(models.Model):
    """
    Agenda pública de ausências e reposições de aulas/atendimentos dos professores.
    Exibida no painel de gestão e na aba dedicada do Totem para consulta dos alunos.
    """
    tipo = models.CharField(
        max_length=20,
        choices=TIPO_AGENDA_ATENDIMENTO_CHOICES,
        default='ausencia',
        verbose_name='Tipo de Aviso'
    )
    professor = models.ForeignKey(
        'professores.Professor',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='avisos_atendimento',
        verbose_name='Professor (Cadastro)'
    )
    nome_professor = models.CharField(
        max_length=200,
        verbose_name='Nome do Professor (como exibido ao aluno)',
        help_text='Ex: Prof. Vitor, Prof. Fernando, Prof.ª Viviane'
    )
    disciplina = models.CharField(
        max_length=500,
        blank=True,
        verbose_name='Disciplina(s)',
        help_text='Ex: Matemática, Filosofia & Sociologia, História'
    )
    data = models.DateField(
        db_index=True,
        verbose_name='Data'
    )
    hora_inicio = models.TimeField(
        verbose_name='Horário'
    )
    hora_fim = models.TimeField(
        null=True,
        blank=True,
        verbose_name='Horário de Término (Opcional)'
    )
    titulo = models.CharField(
        max_length=500,
        blank=True,
        verbose_name='Mensagem / Descrição no Calendário',
        help_text='Deixe em branco para gerar automaticamente (Ex: Não haverá atendimento com o Prof. ...)'
    )
    observacoes = models.TextField(
        blank=True,
        verbose_name='Observações para os Alunos (Opcional)'
    )
    visivel_totem = models.BooleanField(
        default=True,
        verbose_name='Visível no Totem para os Alunos'
    )
    criado_por = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='agenda_atendimentos_criados',
        verbose_name='Registrado por'
    )
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Ausência / Reposição de Atendimento'
        verbose_name_plural = 'Ausências e Reposições de Atendimento'
        ordering = ['data', 'hora_inicio', 'nome_professor']

    def save(self, *args, **kwargs):
        if self.professor and not self.nome_professor:
            primeiro = self.professor.nome_completo.split()[0]
            prefixo = 'Prof.ª' if self.professor.sexo and self.professor.sexo.upper().startswith('F') else 'Prof.'
            self.nome_professor = f'{prefixo} {primeiro}'
        if self.professor and not self.disciplina:
            discs = list(self.professor.disciplinas_lecionadas.values_list('nome', flat=True))
            self.disciplina = (' & '.join(discs) if discs else (self.professor.disciplina_ingresso or ''))[:500]
        if not self.titulo:
            disc_part = f' ({self.disciplina})' if self.disciplina else ''
            if self.tipo == 'ausencia':
                self.titulo = f'Não haverá atendimento com {self.nome_professor}{disc_part}'
            elif self.tipo == 'reposicao':
                self.titulo = f'Reposição de atendimento com {self.nome_professor}{disc_part}'
            else:
                self.titulo = f'Alteração de atendimento com {self.nome_professor}{disc_part}'
        self.nome_professor = (self.nome_professor or '')[:200]
        self.disciplina = (self.disciplina or '')[:500]
        self.titulo = (self.titulo or '')[:500]
        super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.data:%d/%m/%Y} {self.hora_inicio:%H:%M} — {self.titulo}'

    @property
    def badge_color(self):
        cores = {
            'ausencia': 'danger',
            'reposicao': 'success',
            'alteracao': 'warning',
        }
        return cores.get(self.tipo, 'secondary')

