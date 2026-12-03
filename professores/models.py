"""
App: professores
Modelo completo do professor com cálculo automático de tempo na escola.
"""
from django.db import models
from django.utils import timezone
from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from dateutil.relativedelta import relativedelta


DISCIPLINAS_CHOICES = [
    ('portugues', 'Língua Portuguesa'),
    ('ingles', 'Língua Inglesa'),
    ('espanhol', 'Língua Espanhola'),
    ('artes', 'Artes / Educação Artística'),
    ('educacao_fisica', 'Educação Física'),
    ('biologia', 'Ciências / Biologia'),
    ('quimica', 'Química'),
    ('fisica', 'Física'),
    ('historia', 'História'),
    ('geografia', 'Geografia'),
    ('filosofia', 'Filosofia'),
    ('sociologia', 'Sociologia'),
    ('matematica', 'Matemática'),
    ('outro', 'Outro'),
]

CARGO_CHOICES = [
    ('professor_i', 'Professor I'),
    ('professor_ii', 'Professor II'),
    ('professor_adjunto_i', 'Professor Adjunto I'),
    ('professor_adjunto_ii', 'Professor Adjunto II'),
    ('outro', 'Outro'),
]

DIA_SEMANA_CHOICES = [
    ('segunda', 'Segunda-feira'),
    ('terca', 'Terça-feira'),
    ('quarta', 'Quarta-feira'),
    ('quinta', 'Quinta-feira'),
    ('sexta', 'Sexta-feira'),
    ('sabado', 'Sábado'),
]

FUNCAO_ADMINISTRATIVA_CHOICES = [
    ('', 'Nenhuma / Regência em Sala (Docente)'),
    ('diretor_geral', 'Diretor Geral'),
    ('diretor_adjunto', 'Diretor Adjunto'),
    ('coordenador_pedagogico', 'Coordenador Pedagógico'),
    ('orientador_educacional', 'Orientador Educacional'),
    ('assistente_departamento_pessoal', 'Assistente de Departamento Pessoal'),
    ('outro', 'Outra Função Administrativa'),
]

ABRANGENCIA_DESVIO_CHOICES = [
    ('ambas', 'Ambas as Matrículas no Desvio (Acumulação Total no Cargo Administrativo)'),
    ('mat1', 'Apenas na 1ª Matrícula (2ª Matrícula continua em Sala de Aula)'),
    ('mat2', 'Apenas na 2ª Matrícula (1ª Matrícula continua em Sala de Aula)'),
]

TIPO_ATIVIDADE_CHOICES = [
    ('docencia', 'Regência / Atendimento em Sala ou Cabine'),
    ('administrativa', 'Expediente Administrativo / Direção / Coordenação'),
    ('planejamento', 'Planejamento / Atividade Extraclasse'),
    ('outro', 'Outro'),
]

LOCAL_CHOICES = [
    ('cabine_linguagens', 'Cabine de Linguagens'),
    ('cabine_matematica', 'Cabine de Matemática'),
    ('cabine_ciencias_natureza', 'Cabine de Ciências da Natureza'),
    ('cabine_ciencias_humanas', 'Cabine de Ciências Humanas'),
    ('auditorio', 'Auditório'),
    ('secretaria', 'Secretaria'),
    ('direcao_geral', 'Direção Geral / Gabinete'),
    ('direcao_adjunta', 'Direção Adjunta'),
    ('coordenacao_pedagogica', 'Coordenação Pedagógica'),
    ('orientacao_educacional', 'Orientação Educacional'),
    ('departamento_pessoal', 'Departamento Pessoal / RH'),
    ('outro', 'Outro'),
]


class Professor(models.Model):
    """Dados completos do professor."""

    # ── Identificação ──────────────────────────────────────
    cpf = models.CharField(
        max_length=11, unique=True, verbose_name='CPF',
        help_text='Somente números.'
    )
    id_vinculo = models.CharField(
        max_length=30, blank=True, verbose_name='ID / Vínculo',
        help_text='Ex: 40645924/2'
    )
    matricula = models.CharField(max_length=20, unique=True, verbose_name='Matrícula')
    
    # ── Acumulação (2ª Matrícula / Cargo na escola) ────────
    id_vinculo_acumulacao = models.CharField(
        max_length=30, blank=True, verbose_name='ID / Vínculo (2ª Matrícula)'
    )
    matricula_acumulacao = models.CharField(
        max_length=20, blank=True, verbose_name='Matrícula acumulação',
        help_text='Preencha apenas se o professor acumula cargo.'
    )
    SITUACAO_CHOICES = [
        ('ativo', 'Ativo(a)'),
        ('aposentado', 'Aposentado(a)'),
        ('licenca', 'Em Licença'),
        ('saida', 'Inativo / Transferido(a)'),
    ]

    SITUACAO_MAT2_CHOICES = [
        ('n_a', 'Não Possui 2ª Matrícula'),
        ('ativo', 'Ativo(a)'),
        ('aposentado', 'Aposentado(a)'),
        ('licenca', 'Em Licença'),
        ('saida', 'Inativo / Transferido(a)'),
    ]

    situacao_matricula_1 = models.CharField(
        max_length=20, choices=SITUACAO_CHOICES, default='ativo',
        verbose_name='Situação da 1ª Matrícula'
    )
    situacao_matricula_2 = models.CharField(
        max_length=20, choices=SITUACAO_MAT2_CHOICES, default='n_a',
        verbose_name='Situação da 2ª Matrícula'
    )

    cargo_acumulacao = models.CharField(
        max_length=150, blank=True, verbose_name='Cargo (2ª Matrícula)'
    )
    disciplina_ingresso_acumulacao = models.CharField(
        max_length=150, blank=True, verbose_name='Disciplina de Ingresso (2ª Matrícula)'
    )
    funcao_acumulacao = models.CharField(
        max_length=150, blank=True, verbose_name='Função (2ª Matrícula)'
    )
    funcao_administrativa_acumulacao = models.CharField(
        max_length=50, choices=FUNCAO_ADMINISTRATIVA_CHOICES, blank=True, default='',
        verbose_name='Função Administrativa (2ª Matrícula)',
        help_text='Função administrativa da 2ª matrícula, caso atue em desvio de função.'
    )
    ch_total_acumulacao = models.PositiveIntegerField(
        null=True, blank=True, verbose_name='CH Total (2ª Matrícula)'
    )
    tempos_aula_acumulacao = models.PositiveIntegerField(
        null=True, blank=True,
        verbose_name='Tempos de Aula (2ª Matrícula)',
        help_text='Quantidade de tempos semanais de aula lecionados na escola pela 2ª matrícula.'
    )
    acumulacao_nesta_escola = models.BooleanField(
        default=False,
        verbose_name='2ª Matrícula leciona nesta escola (CEJA)?',
        help_text='Marque se o professor leciona com as duas matrículas nesta unidade escolar.'
    )
    data_admissao_acumulacao = models.DateField(
        null=True, blank=True, verbose_name='Data Admissão no Estado (2ª Matrícula)'
    )
    data_ci_movimentacao_acumulacao = models.DateField(
        null=True, blank=True, verbose_name='Data da CI de Movimentação (2ª Matrícula)',
        help_text='Data da CI referente à 2ª matrícula nesta escola.'
    )
    data_ingresso_unidade_acumulacao = models.DateField(
        null=True, blank=True, verbose_name='Data de Chegada na Escola / Ingresso (2ª Matrícula)',
        help_text='Data de chegada nesta unidade escolar referente à 2ª matrícula.'
    )
    nome_completo = models.CharField(max_length=200, verbose_name='Nome completo')

    # ── Cargo e disciplina ─────────────────────────────────
    cargo = models.CharField(max_length=150, verbose_name='Cargo')
    disciplina_ingresso = models.CharField(
        max_length=150, blank=True, verbose_name='Disciplina de ingresso'
    )
    funcao = models.CharField(max_length=150, blank=True, verbose_name='Função')
    tipo_funcao = models.CharField(max_length=100, blank=True, verbose_name='Tipo de Função')
    regime_contratacao = models.CharField(max_length=100, blank=True, verbose_name='Regime de Contratação')

    # ── Função Administrativa / Desvio de Função ──────────
    funcao_administrativa = models.CharField(
        max_length=50, choices=FUNCAO_ADMINISTRATIVA_CHOICES, blank=True, default='',
        verbose_name='Função Administrativa / Gestão',
        help_text='Diretor Geral, Diretor Adjunto, Coordenador Pedagógico, Orientador Educacional, Assistente de DP, etc.'
    )
    em_desvio_funcao = models.BooleanField(
        default=False,
        verbose_name='Em Desvio de Função / Administrativo',
        help_text='Indica se o professor atua em função administrativa em vez de lecionar em turmas.'
    )
    ch_administrativa = models.PositiveIntegerField(
        null=True, blank=True,
        verbose_name='Carga Horária Administrativa (Horas/Semana)',
        help_text='Horas semanais a cumprir na função administrativa (Ex: 40h, 30h, 20h).'
    )
    abrangencia_desvio = models.CharField(
        max_length=20,
        choices=ABRANGENCIA_DESVIO_CHOICES,
        default='ambas',
        verbose_name='Abrangência do Desvio / Matrículas',
        help_text='Define se ambas as matrículas acumulam no desvio ou se uma delas continua em sala de aula.'
    )

    disciplinas_lecionadas = models.ManyToManyField(
        'Disciplina',
        blank=True,
        verbose_name='Disciplinas que leciona na escola',
        related_name='professores'
    )

    # ── Datas ──────────────────────────────────────────────
    data_admissao = models.DateField(null=True, blank=True, verbose_name='Data de Admissão')
    data_nomeacao = models.DateField(null=True, blank=True, verbose_name='Data de Nomeação')
    data_ci_movimentacao = models.DateField(
        null=True, blank=True, verbose_name='Data da CI de movimentação'
    )
    data_ingresso_unidade = models.DateField(
        null=True, blank=True, verbose_name='Data de ingresso na unidade'
    )

    # ── Carga Horária & Acumulação ─────────────────────────
    ch_planejamento = models.PositiveIntegerField(null=True, blank=True, verbose_name='CH Planejamento')
    ch_regencia = models.PositiveIntegerField(null=True, blank=True, verbose_name='CH Regência')
    ch_complementacao = models.PositiveIntegerField(null=True, blank=True, verbose_name='CH Complementação')
    ch_total = models.PositiveIntegerField(null=True, blank=True, verbose_name='CH Total (1ª Matrícula)')
    tempos_aula = models.PositiveIntegerField(
        null=True, blank=True,
        verbose_name='Tempos de Aula (1ª Matrícula)',
        help_text='Quantidade de tempos semanais de aula lecionados na escola pela 1ª matrícula.'
    )
    acumulacao = models.CharField(max_length=100, blank=True, verbose_name='Acumulação')

    # ── Dados Pessoais & Endereço ─────────────────────────
    data_nascimento = models.DateField(null=True, blank=True, verbose_name='Data de Nascimento')
    sexo = models.CharField(max_length=10, blank=True, verbose_name='Sexo')
    endereco = models.CharField(max_length=250, blank=True, verbose_name='Endereço')
    numero = models.CharField(max_length=20, blank=True, verbose_name='Número')
    complemento = models.CharField(max_length=100, blank=True, verbose_name='Complemento')
    bairro = models.CharField(max_length=100, blank=True, verbose_name='Bairro')
    municipio = models.CharField(max_length=100, blank=True, verbose_name='Município')

    # ── Classificação (ordem de chegada) ───────────────────
    classificacao = models.PositiveIntegerField(
        verbose_name='Classificação',
        help_text='Ordem de chegada: 1 = professor com mais tempo na escola.',
        null=True, blank=True
    )

    # ── Contato ────────────────────────────────────────────
    email = models.EmailField(blank=True, verbose_name='E-mail Interno')
    email_google = models.EmailField(blank=True, verbose_name='E-mail Google')
    email_alternativo = models.EmailField(blank=True, verbose_name='E-mail Alternativo')
    telefone = models.CharField(max_length=50, blank=True, verbose_name='Telefone')
    celular = models.CharField(max_length=50, blank=True, verbose_name='Celular')
    foto = models.ImageField(
        upload_to='professores/fotos/', blank=True, null=True, verbose_name='Foto'
    )

    # ── Status ─────────────────────────────────────────────
    ativo = models.BooleanField(default=True, verbose_name='Ativo na escola')
    data_saida = models.DateField(null=True, blank=True, verbose_name='Data de saída')
    observacoes = models.TextField(blank=True, verbose_name='Observações')

    # ── Timestamps ─────────────────────────────────────────
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Professor'
        verbose_name_plural = 'Professores'
        ordering = ['classificacao', 'nome_completo']

    def __str__(self):
        disc = self.disciplina_ingresso or self.cargo or ''
        return f'{self.nome_completo} — {disc}' if disc else self.nome_completo

    @property
    def tempo_na_escola(self):
        """Retorna string com anos e meses desde o ingresso na unidade."""
        if not self.data_ingresso_unidade:
            return 'Não informado'
        hoje = timezone.now().date()
        diff = relativedelta(hoje, self.data_ingresso_unidade)
        partes = []
        if diff.years:
            partes.append(f'{diff.years} ano{"s" if diff.years > 1 else ""}')
        if diff.months:
            partes.append(f'{diff.months} mês' if diff.months == 1 else f'{diff.months} meses')
        return ' e '.join(partes) if partes else 'Menos de 1 mês'

    @property
    def data_ingresso_escola_acumulacao_efetiva(self):
        """Retorna a data de chegada na escola da 2ª matrícula (apenas se leciona nesta escola)."""
        if not self.acumulacao_nesta_escola:
            return None
        return self.data_ingresso_unidade_acumulacao or self.data_ci_movimentacao_acumulacao

    @property
    def tempo_na_escola_acumulacao(self):
        """Retorna string com anos e meses desde o ingresso na unidade referente à 2ª matrícula."""
        if not self.acumulacao_nesta_escola:
            return None
        data_ref = self.data_ingresso_escola_acumulacao_efetiva
        if not data_ref:
            return None
        hoje = timezone.now().date()
        diff = relativedelta(hoje, data_ref)
        partes = []
        if diff.years:
            partes.append(f'{diff.years} ano{"s" if diff.years > 1 else ""}')
        if diff.months:
            partes.append(f'{diff.months} mês' if diff.months == 1 else f'{diff.months} meses')
        return ' e '.join(partes) if partes else 'Menos de 1 mês'

    @property
    def tempo_na_escola_dias(self):
        """Retorna total de dias para fins de ordenação."""
        if not self.data_ingresso_unidade:
            return 0
        return (timezone.now().date() - self.data_ingresso_unidade).days

    @property
    def nome_curto(self):
        partes = self.nome_completo.split()
        if len(partes) >= 2:
            return f'{partes[0]} {partes[-1]}'
        return self.nome_completo

    @property
    def is_desviado_administrativo(self):
        """Indica se o servidor atua em desvio de função / gestão administrativa."""
        return bool(self.em_desvio_funcao or self.funcao_administrativa)

    @property
    def rotulo_funcao_administrativa(self):
        """Nome formatado da função administrativa exercida."""
        return dict(FUNCAO_ADMINISTRATIVA_CHOICES).get(self.funcao_administrativa, '')

    @property
    def mat1_em_desvio(self):
        """Retorna True se a 1ª matrícula estiver em desvio administrativo."""
        if not self.is_desviado_administrativo:
            return False
        if not self.matricula_acumulacao:
            return True
        return self.abrangencia_desvio in ['mat1', 'ambas']

    @property
    def mat2_em_desvio(self):
        """Retorna True se a 2ª matrícula estiver em desvio administrativo."""
        if not self.is_desviado_administrativo or not self.matricula_acumulacao:
            return False
        return self.abrangencia_desvio in ['mat2', 'ambas']

    @property
    def tem_multiplos_vinculos_na_escola(self):
        """Retorna True se o professor possui 2 vínculos/matrículas cadastrados."""
        return bool(self.matricula_acumulacao)

    @property
    def mat1_em_sala(self):
        """Retorna True se a 1ª matrícula leciona em sala de aula nesta escola."""
        if self.situacao_matricula_1 != 'ativo':
            return False
        return not self.mat1_em_desvio

    @property
    def mat2_em_sala(self):
        """Retorna True se a 2ª matrícula leciona em sala de aula nesta escola."""
        if not self.matricula_acumulacao or not self.acumulacao_nesta_escola:
            return False
        if self.situacao_matricula_2 != 'ativo':
            return False
        return not self.mat2_em_desvio

    @property
    def descricao_desvio_matriculas(self):
        """Descrição textual da abrangência para exibição nas telas."""
        if not self.is_desviado_administrativo:
            return 'Em sala de aula'
        nome_funcao = self.rotulo_funcao_administrativa or 'Função Administrativa'
        if not self.matricula_acumulacao:
            return nome_funcao
        if self.abrangencia_desvio == 'ambas':
            return f'{nome_funcao} (Ambas as Matrículas)'
        elif self.abrangencia_desvio == 'mat1':
            return f'{nome_funcao} (1ª Mat.) + Sala de Aula (2ª Mat.)'
        elif self.abrangencia_desvio == 'mat2':
            return f'Sala de Aula (1ª Mat.) + {nome_funcao} (2ª Mat.)'
        return nome_funcao

    @property
    def regencia_efetiva(self):
        """Retorna a regência calculada da 1ª matrícula."""
        if self.ch_regencia is not None:
            return self.ch_regencia
        return self.tempos_aula or 0

    @property
    def planejamento_efetivo(self):
        """Retorna o planejamento calculado da 1ª matrícula."""
        if self.ch_planejamento is not None:
            return self.ch_planejamento
        if self.ch_total is not None and self.tempos_aula is not None:
            return max(0, self.ch_total - self.tempos_aula)
        return 0

    @property
    def total_tempos_aula(self):
        """Retorna a soma dos tempos de aula lecionados nesta escola considerando se a matrícula está ativa em sala."""
        t1_val = self.tempos_aula if self.tempos_aula is not None else (self.ch_regencia or 0)
        t1 = t1_val if self.mat1_em_sala else 0
        t2 = (self.tempos_aula_acumulacao or 0) if self.mat2_em_sala else 0
        return t1 + t2

    def save(self, *args, **kwargs):
        if self.funcao_administrativa:
            self.em_desvio_funcao = True
            if not self.ch_administrativa and self.ch_total:
                self.ch_administrativa = self.ch_total
            elif self.ch_administrativa and not self.ch_total:
                self.ch_total = self.ch_administrativa
        elif not self.em_desvio_funcao:
            self.funcao_administrativa = ''
        if not self.matricula_acumulacao:
            self.abrangencia_desvio = 'ambas'
        
        # Sincroniza regência e planejamento automaticamente
        if self.tempos_aula is not None:
            self.ch_regencia = self.tempos_aula
        if self.ch_total is not None and self.ch_regencia is not None:
            if self.ch_total >= self.ch_regencia:
                self.ch_planejamento = self.ch_total - self.ch_regencia
        super().save(*args, **kwargs)


class Disciplina(models.Model):
    """Disciplinas disponíveis na escola."""
    nome = models.CharField(max_length=100, unique=True, verbose_name='Disciplina')
    area = models.CharField(max_length=100, blank=True, verbose_name='Área do conhecimento')
    cor = models.CharField(max_length=7, default='#1565C0', verbose_name='Cor (hex)')

    class Meta:
        verbose_name = 'Disciplina'
        verbose_name_plural = 'Disciplinas'
        ordering = ['nome']

    def __str__(self):
        return self.nome


class UnidadeEscolar(models.Model):
    """
    Unidades Escolares (Sede e Unidades Vinculadas / Filiais / Extensões).
    """
    TIPO_CHOICES = [
        ('sede', 'Sede Principal'),
        ('vinculada', 'Unidade Vinculada / Filial'),
    ]

    nome = models.CharField(max_length=150, verbose_name='Nome da Unidade')
    tipo = models.CharField(max_length=20, choices=TIPO_CHOICES, default='sede', verbose_name='Tipo de Unidade')
    codigo = models.CharField(max_length=30, blank=True, verbose_name='Código / Sigla')
    endereco = models.CharField(max_length=255, blank=True, verbose_name='Endereço Completo')
    telefone = models.CharField(max_length=30, blank=True, verbose_name='Telefone')
    ativo = models.BooleanField(default=True, verbose_name='Ativo')
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Unidade Escolar'
        verbose_name_plural = 'Unidades Escolares'
        ordering = ['tipo', 'nome']

    def __str__(self):
        sufixo = " (Sede)" if self.tipo == 'sede' else " (Vinculada)"
        return f'{self.nome}{sufixo}'


class HorarioProfessor(models.Model):
    """
    Horário semanal do professor nesta escola.
    Professores informam sua disponibilidade anualmente.
    """
    professor = models.ForeignKey(
        Professor, on_delete=models.CASCADE,
        related_name='horarios', verbose_name='Professor'
    )
    unidade = models.ForeignKey(
        UnidadeEscolar, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='horarios_professores',
        verbose_name='Unidade / Filial'
    )
    ano_letivo = models.PositiveIntegerField(verbose_name='Ano letivo')
    dia_semana = models.CharField(max_length=10, choices=DIA_SEMANA_CHOICES, verbose_name='Dia da semana')
    tipo_atividade = models.CharField(
        max_length=30, choices=TIPO_ATIVIDADE_CHOICES, default='docencia',
        verbose_name='Tipo de Atividade'
    )
    hora_inicio = models.TimeField(verbose_name='Início')
    hora_fim = models.TimeField(verbose_name='Fim')
    local = models.CharField(max_length=40, choices=LOCAL_CHOICES, verbose_name='Local')
    local_descricao = models.CharField(
        max_length=100, blank=True,
        verbose_name='Descrição do local',
        help_text='Ex: Sala 204, Gabinete, etc.'
    )
    aprovado = models.BooleanField(
        default=False, verbose_name='Aprovado pela direção'
    )
    observacoes = models.TextField(blank=True, verbose_name='Observações')
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Horário do Professor'
        verbose_name_plural = 'Horários dos Professores'
        ordering = ['ano_letivo', 'dia_semana', 'hora_inicio']

    @property
    def duracao_minutos(self):
        if self.hora_inicio and self.hora_fim:
            t_inicio = self.hora_inicio.hour * 60 + self.hora_inicio.minute
            t_fim = self.hora_fim.hour * 60 + self.hora_fim.minute
            return max(0, t_fim - t_inicio)
        return 0

    @property
    def duracao_horas(self):
        return round(self.duracao_minutos / 60.0, 2)

    @property
    def dia_semana_codigo(self):
        s = str(self.dia_semana or '').lower().strip()
        if 'seg' in s: return 'seg'
        if 'ter' in s: return 'ter'
        if 'qua' in s: return 'qua'
        if 'qui' in s: return 'qui'
        if 'sex' in s: return 'sex'
        if 'sab' in s or 'sáb' in s: return 'sab'
        if 'dom' in s: return 'dom'
        return s

    @property
    def dia_semana_nome(self):
        nomes = {
            'seg': 'Segunda-feira',
            'ter': 'Terça-feira',
            'qua': 'Quarta-feira',
            'qui': 'Quinta-feira',
            'sex': 'Sexta-feira',
            'sab': 'Sábado',
            'dom': 'Domingo',
        }
        return nomes.get(self.dia_semana_codigo, str(self.dia_semana))

    def __str__(self):
        u_nome = f" — {self.unidade.nome}" if self.unidade else ""
        return f'{self.professor.nome_curto}{u_nome} — {self.get_dia_semana_display()} {self.hora_inicio.strftime("%H:%M")}-{self.hora_fim.strftime("%H:%M")}'


class ConfiguracaoEscola(models.Model):
    """Configuração Geral da Escola por Unidade Escolar e Ano Letivo."""

    unidade = models.ForeignKey(
        UnidadeEscolar, on_delete=models.CASCADE,
        related_name='configuracoes', verbose_name='Unidade Escolar',
        null=True, blank=True
    )
    ano_letivo = models.PositiveIntegerField(
        verbose_name='Ano Letivo',
        help_text='Ex: 2026'
    )
    ativo = models.BooleanField(
        default=True, verbose_name='Ano Letivo Atual / Ativo'
    )
    duracao_hora_aula = models.PositiveIntegerField(
        default=50, verbose_name='Duração da Hora/Aula (Minutos)',
        help_text='Padrão: 50 minutos'
    )
    horario_abertura = models.TimeField(
        default='07:00', verbose_name='Horário de Abertura'
    )
    horario_fechamento = models.TimeField(
        default='22:00', verbose_name='Horário de Fechamento'
    )

    # Dias e Horários Específicos de Funcionamento (Segunda a Domingo)
    func_segunda = models.BooleanField(default=True, verbose_name='Segunda-feira')
    seg_abertura = models.TimeField(default='08:50', verbose_name='Abertura Segunda')
    seg_fechamento = models.TimeField(default='20:30', verbose_name='Fechamento Segunda')

    func_terca = models.BooleanField(default=True, verbose_name='Terça-feira')
    ter_abertura = models.TimeField(default='08:50', verbose_name='Abertura Terça')
    ter_fechamento = models.TimeField(default='20:30', verbose_name='Fechamento Terça')

    func_quarta = models.BooleanField(default=True, verbose_name='Quarta-feira')
    qua_abertura = models.TimeField(default='08:50', verbose_name='Abertura Quarta')
    qua_fechamento = models.TimeField(default='20:30', verbose_name='Fechamento Quarta')

    func_quinta = models.BooleanField(default=True, verbose_name='Quinta-feira')
    qui_abertura = models.TimeField(default='08:50', verbose_name='Abertura Quinta')
    qui_fechamento = models.TimeField(default='20:30', verbose_name='Fechamento Quinta')

    func_sexta = models.BooleanField(default=True, verbose_name='Sexta-feira')
    sex_abertura = models.TimeField(default='08:50', verbose_name='Abertura Sexta')
    sex_fechamento = models.TimeField(default='17:00', verbose_name='Fechamento Sexta')

    func_sabado = models.BooleanField(default=False, verbose_name='Sábado')
    sab_abertura = models.TimeField(default='08:00', verbose_name='Abertura Sábado')
    sab_fechamento = models.TimeField(default='12:00', verbose_name='Fechamento Sábado')

    func_domingo = models.BooleanField(default=False, verbose_name='Domingo')
    dom_abertura = models.TimeField(default='08:00', verbose_name='Abertura Domingo')
    dom_fechamento = models.TimeField(default='12:00', verbose_name='Fechamento Domingo')

    observacoes = models.TextField(blank=True, verbose_name='Observações do Ano Letivo')

    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Configuração da Escola'
        verbose_name_plural = 'Configurações da Escola'
        ordering = ['-ano_letivo']
        unique_together = ['unidade', 'ano_letivo']

    def __str__(self):
        status = ' (Ativo)' if self.ativo else ''
        u_str = f" — {self.unidade.nome}" if self.unidade else ""
        return f'Ano Letivo {self.ano_letivo}{u_str}{status}'


class DisciplinaOfertada(models.Model):
    """Disciplinas ofertadas e carga horária (horas/aula) por Ano Letivo."""

    configuracao = models.ForeignKey(
        ConfiguracaoEscola, on_delete=models.CASCADE,
        related_name='disciplinas_ofertadas', verbose_name='Ano Letivo'
    )
    disciplina = models.ForeignKey(
        Disciplina, on_delete=models.CASCADE,
        related_name='ofertas', verbose_name='Disciplina'
    )
    horas_aula_semanais = models.PositiveIntegerField(
        default=4, verbose_name='Horas/Aula Semanais (50 min cada)'
    )
    carga_horaria_total = models.PositiveIntegerField(
        default=80, verbose_name='Carga Horária Total (Horas)'
    )
    ativo = models.BooleanField(default=True, verbose_name='Ofertada no Ano')

    class Meta:
        verbose_name = 'Disciplina Ofertada'
        verbose_name_plural = 'Disciplinas Ofertadas'
        unique_together = ['configuracao', 'disciplina']

    def __str__(self):
        return f'{self.disciplina.nome} — {self.configuracao.ano_letivo} ({self.horas_aula_semanais} h/a)'

    @property
    def local_display(self):
        if self.local == 'outro' and self.local_descricao:
            return self.local_descricao
        return self.get_local_display() if hasattr(self, 'get_local_display') else ''


class TurmaComponente(models.Model):
    """
    Turma ou Componente Curricular ofertado no Ano Letivo e Unidade Escolar.
    Ex: TURMA/TEMPOS: CEJAS-C1L-080 (8 tempos) ou CEJAS-E32-100 (10 tempos).
    """
    configuracao = models.ForeignKey(
        ConfiguracaoEscola, on_delete=models.CASCADE,
        related_name='turmas', verbose_name='Ano Letivo / Unidade'
    )
    codigo_turma = models.CharField(
        max_length=50, verbose_name='Código da Turma / Componente',
        help_text='Ex: CEJAS-C1L-080, CEJAS-E32-100'
    )
    disciplina_ofertada = models.ForeignKey(
        DisciplinaOfertada, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='turmas', verbose_name='Disciplina Ofertada Relacionada'
    )
    area = models.CharField(
        max_length=150, blank=True, verbose_name='Área do Conhecimento',
        help_text='Ex: Linguagens, Ciências da Natureza, Matemática, Ciências Humanas'
    )
    trilha_nucleo = models.CharField(
        max_length=200, blank=True, verbose_name='Trilha de Aprofundamento / Núcleo Integrador',
        help_text='Ex: TRILHA DE APROFUNDAMENTO, NÚCLEO INTEGRADOR, ELETIVA 3 CATÁLOGO 2'
    )
    disciplina_nome = models.CharField(
        max_length=200, verbose_name='Nome da Disciplina / Componente',
        help_text='Ex: COMPONENTE DE ÁREA 1 LINGUAGENS, CLUBE DA LEITURA'
    )
    tempos_requeridos = models.PositiveIntegerField(
        default=8, verbose_name='Carga Horária Exigida (em Tempos de 50 min)',
        help_text='Quantidade de tempos a alocar no quadro (ex: 8 ou 10)'
    )
    observacoes = models.TextField(blank=True, verbose_name='Observações')
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Turma / Componente Curricular'
        verbose_name_plural = 'Turmas / Componentes Curriculares'
        ordering = ['codigo_turma', 'disciplina_nome']

    def __str__(self):
        return f'{self.codigo_turma} — {self.disciplina_nome} ({self.configuracao.ano_letivo})'

    @property
    def tempos_alocados(self):
        from django.db.models import Q
        return self.alocacoes.filter(Q(professor__isnull=False) | Q(professor_2__isnull=False)).count()

    @property
    def status_ok(self):
        return self.tempos_alocados == self.tempos_requeridos

    @property
    def status_display(self):
        alocados = self.tempos_alocados
        if alocados == self.tempos_requeridos:
            return 'OK'
        elif alocados > self.tempos_requeridos:
            return f'Excesso ({alocados}/{self.tempos_requeridos})'
        return f'Pendente ({alocados}/{self.tempos_requeridos})'

    @property
    def codigo_abrev(self):
        nome_clean = (self.disciplina_nome or '').upper().strip()
        area_clean = (self.area or '').upper().strip()
        
        import re
        m_comp = re.search(r'COMPONENTE.*?(\d+)', nome_clean) or re.search(r'ÁREA.*?(\d+)', nome_clean) or re.search(r'C(\d+)', nome_clean)
        num = m_comp.group(1) if m_comp else ''
        
        if num:
            if 'CIÊNCIAS' in nome_clean or 'NATUREZA' in nome_clean or 'BIOLOGIA' in nome_clean or 'CIÊNCIAS' in area_clean:
                return f'CEJA-C{num}C'
            elif 'HUMANAS' in nome_clean or 'HISTÓRIA' in nome_clean or 'GEOGRAFIA' in nome_clean or 'HUMANAS' in area_clean:
                return f'CEJA-C{num}H'
            elif 'LINGUAGENS' in nome_clean or 'PORTUGUÊS' in nome_clean or 'LINGUAGENS' in area_clean:
                return f'CEJA-C{num}L'
            elif 'MATEMÁTICA' in nome_clean or 'MATEMÁTICA' in area_clean:
                return f'CEJA-C{num}M'

        if 'ARTE' in nome_clean: return 'CEJA-ART'
        if 'BIOLOG' in nome_clean: return 'CEJA-BIO'
        if 'CIÊNCI' in nome_clean: return 'CEJA-CIÊ'
        if 'EDUCAÇ' in nome_clean or ('FÍSICA' in nome_clean and 'EDUCA' in nome_clean): return 'CEJA-EDF'
        if 'ESPANH' in nome_clean: return 'CEJA-ESP'
        if 'FILOSOF' in nome_clean: return 'CEJA-FIL'
        if 'FÍSIC' in nome_clean: return 'CEJA-FIS'
        if 'GEOGRAF' in nome_clean: return 'CEJA-GEO'
        if 'HISTÓR' in nome_clean: return 'CEJA-HIS'
        if 'INGLÊ' in nome_clean: return 'CEJA-ING'
        if 'PORTUG' in nome_clean: return 'CEJA-POR'
        if 'QUÍMIC' in nome_clean: return 'CEJA-QUI'
        if 'SOCIOL' in nome_clean: return 'CEJA-SOC'

        clean = re.sub(r'^CEJAS?-?', '', self.codigo_turma)
        clean = re.sub(r'-\d+$', '', clean)
        return f'CEJA-{clean}'

    @property
    def total_professores_alocados_count(self):
        p1 = set(self.alocacoes.filter(professor__isnull=False).values_list('professor_id', flat=True))
        p2 = set(self.alocacoes.filter(professor_2__isnull=False).values_list('professor_2_id', flat=True))
        prof_ids = p1.union(p2)
        count = len(prof_ids)
        if count == 0:
            return "0 alocados"
        elif count == 1:
            return "1 professor alocado"
        return f"{count} professores alocados"

    @property
    def professores_alocados_nomes(self):
        from django.db.models import Q
        alocacoes = self.alocacoes.filter(
            Q(professor__isnull=False) | Q(professor_2__isnull=False)
        ).select_related('professor', 'professor_2')
        nomes = []
        for al in alocacoes:
            if al.rotulo_exibicao:
                for part in al.rotulo_exibicao.split(' / '):
                    part_clean = part.strip()
                    if part_clean and part_clean not in nomes:
                        nomes.append(part_clean)
            else:
                if al.professor and al.professor.nome_curto not in nomes:
                    nomes.append(al.professor.nome_curto)
                if al.professor_2 and al.professor_2.nome_curto not in nomes:
                    nomes.append(al.professor_2.nome_curto)
        return ', '.join(nomes) if nomes else 'Nenhum alocado'


class AlocacaoHorarioTurma(models.Model):
    """
    Alocação de professor(es) em um slot de tempo e dia da semana para uma Turma.
    Suporta Co-regência (dois professores no mesmo tempo).
    """
    turma = models.ForeignKey(
        TurmaComponente, on_delete=models.CASCADE,
        related_name='alocacoes', verbose_name='Turma'
    )
    dia_semana = models.CharField(
        max_length=10, choices=DIA_SEMANA_CHOICES, verbose_name='Dia da Semana'
    )
    hora_inicio = models.TimeField(verbose_name='Horário de Início')
    hora_fim = models.TimeField(verbose_name='Horário de Fim')
    professor = models.ForeignKey(
        Professor, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='alocacoes_horario', verbose_name='1º Professor (Principal)'
    )
    vinculo_matricula_1 = models.PositiveSmallIntegerField(
        default=1,
        verbose_name='Vínculo/Matrícula do 1º Professor (1 ou 2)',
        help_text='Indica se a alocação do 1º professor refere-se à sua 1ª matrícula ou à 2ª matrícula.'
    )
    professor_2 = models.ForeignKey(
        Professor, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='alocacoes_horario_secundario', verbose_name='2º Professor (Co-regência / Apoio)'
    )
    vinculo_matricula_2 = models.PositiveSmallIntegerField(
        default=1,
        verbose_name='Vínculo/Matrícula do 2º Professor (1 ou 2)',
        help_text='Indica se a alocação do 2º professor refere-se à sua 1ª matrícula ou à 2ª matrícula.'
    )
    rotulo_exibicao = models.CharField(
        max_length=150, blank=True, verbose_name='Rótulo de Exibição',
        help_text='Nome customizado para exibição no quadro (ex: DELMA / MARCELO)'
    )
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Alocação de Horário'
        verbose_name_plural = 'Alocações de Horários'
        ordering = ['dia_semana', 'hora_inicio']
        unique_together = ['turma', 'dia_semana', 'hora_inicio']

    @property
    def hora_fim_calculada(self):
        """Retorna hora_fim real, garantindo ao menos 50 min de aula se hora_fim <= hora_inicio."""
        if self.hora_inicio:
            if self.hora_fim and self.hora_fim > self.hora_inicio:
                return self.hora_fim
            import datetime
            dt = datetime.datetime.combine(datetime.date.today(), self.hora_inicio) + datetime.timedelta(minutes=50)
            return dt.time()
        return self.hora_fim

    @property
    def duracao_minutos(self):
        if self.hora_inicio:
            fim = self.hora_fim_calculada
            t_inicio = self.hora_inicio.hour * 60 + self.hora_inicio.minute
            t_fim = fim.hour * 60 + fim.minute
            diff = t_fim - t_inicio
            return diff if diff > 0 else 50
        return 50

    @property
    def duracao_horas(self):
        return round(self.duracao_minutos / 60.0, 2)

    @property
    def dia_semana_codigo(self):
        s = str(self.dia_semana or '').lower().strip()
        if 'seg' in s: return 'seg'
        if 'ter' in s: return 'ter'
        if 'qua' in s: return 'qua'
        if 'qui' in s: return 'qui'
        if 'sex' in s: return 'sex'
        if 'sab' in s or 'sáb' in s: return 'sab'
        if 'dom' in s: return 'dom'
        return s

    @property
    def dia_semana_nome(self):
        nomes = {
            'seg': 'Segunda-feira',
            'ter': 'Terça-feira',
            'qua': 'Quarta-feira',
            'qui': 'Quinta-feira',
            'sex': 'Sexta-feira',
            'sab': 'Sábado',
            'dom': 'Domingo',
        }
        return nomes.get(self.dia_semana_codigo, str(self.dia_semana))

    @property
    def matricula_num_1(self):
        if not self.professor:
            return ''
        if self.vinculo_matricula_1 == 2 and self.professor.matricula_acumulacao:
            return self.professor.matricula_acumulacao
        return self.professor.matricula

    @property
    def matricula_num_2(self):
        if not self.professor_2:
            return ''
        if self.vinculo_matricula_2 == 2 and self.professor_2.matricula_acumulacao:
            return self.professor_2.matricula_acumulacao
        return self.professor_2.matricula

    @property
    def tem_multiplos_1(self):
        return bool(self.professor and self.professor.tem_multiplos_vinculos_na_escola)

    @property
    def tem_multiplos_2(self):
        return bool(self.professor_2 and self.professor_2.tem_multiplos_vinculos_na_escola)

    @property
    def rotulo_completo_com_matricula(self):
        """Retorna rótulo dos professores com indicador de Mat. 1 / Mat. 2 se aplicável."""
        parts = []
        if self.professor:
            p1_name = self.professor.nome_curto.upper()
            sufixo1 = f' (Mat. {self.vinculo_matricula_1})' if self.tem_multiplos_1 else ''
            parts.append(f'{p1_name}{sufixo1}')
        if self.professor_2:
            p2_name = self.professor_2.nome_curto.upper()
            sufixo2 = f' (Mat. {self.vinculo_matricula_2})' if self.tem_multiplos_2 else ''
            parts.append(f'{p2_name}{sufixo2}')
        return ' / '.join(parts) if parts else (self.rotulo_exibicao or 'Vazio')

    def __str__(self):
        if self.rotulo_exibicao:
            prof = self.rotulo_exibicao
        else:
            prof = self.rotulo_completo_com_matricula
        return f'{self.turma.codigo_turma} — {self.get_dia_semana_display()} {self.hora_inicio.strftime("%H:%M")}: {prof}'


def recalcular_classificacao_professores():
    """
    Recalcula a classificação oficial dos professores ativos pela ordem da Data da C.I.
    Professores aposentados, em licença ou inativos têm a classificação zerada (None)
    e a numeração dos ativos se ajusta automaticamente.
    """
    from datetime import datetime
    import unicodedata

    def norm(text):
        if not text: return ''
        n = unicodedata.normalize('NFD', text)
        return ''.join(c for c in n if unicodedata.category(c) != 'Mn').lower().strip()

    # 1. Limpa a classificação de inativos / aposentados
    Professor.objects.filter(
        models.Q(ativo=False) | ~models.Q(situacao_matricula_1='ativo')
    ).update(classificacao=None)

    # 2. Busca ativos
    ativos = list(Professor.objects.filter(ativo=True, situacao_matricula_1='ativo'))

    def key_ordem(p):
        d = p.data_ci_movimentacao or p.data_ingresso_unidade or p.data_admissao
        return (d if d else datetime(2099, 1, 1).date(), norm(p.nome_completo))

    ativos.sort(key=key_ordem)

    for rank, p in enumerate(ativos, 1):
        if p.classificacao != rank:
            p.classificacao = rank
            p.save(update_fields=['classificacao'])


# ============================================================
# PASTA DIGITAL DO SERVIDOR (DOCUMENTOS, FOLGAS, ANOTAÇÕES)
# ============================================================

class DocumentoServidor(models.Model):
    """Documentos anexados à pasta digital do servidor (Atestados, CI, Licenças, etc)."""
    CATEGORIA_CHOICES = [
        ('atestado', 'Atestado Médico / Licença'),
        ('ausencia', 'Justificativa de Ausência'),
        ('folga', 'Comprovante de Folga / Compensação'),
        ('documento', 'Documento Pessoal / CI / Contrato'),
        ('outro', 'Outros Documentos'),
    ]
    ABRANGENCIA_CHOICES = [
        ('dia_inteiro', 'Dia Inteiro / Dias'),
        ('tempos', 'Tempos de Aula (50 min cada)'),
        ('horas', 'Horas Cheias'),
        ('minutos', 'Minutos'),
    ]

    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.PositiveIntegerField()
    servidor = GenericForeignKey('content_type', 'object_id')

    titulo = models.CharField(max_length=200, verbose_name='Título / Descrição')
    categoria = models.CharField(max_length=30, choices=CATEGORIA_CHOICES, default='documento', verbose_name='Categoria')
    abrangencia_tipo = models.CharField(max_length=20, choices=ABRANGENCIA_CHOICES, default='dia_inteiro', verbose_name='Abrangência do Atestado/Licença')
    quantidade_tempo = models.DecimalField(max_digits=5, decimal_places=1, default=1.0, verbose_name='Quantidade de Tempo')
    minutos_total = models.IntegerField(default=0, verbose_name='Minutos Totais')
    lancar_banco_horas = models.BooleanField(default=False, verbose_name='Abater/Registrar no Banco de Horas')
    ocorrencia_folga = models.ForeignKey('OcorrenciaFolgaServidor', on_delete=models.SET_NULL, null=True, blank=True, related_name='documentos_anexados', verbose_name='Lançamento no Banco de Horas')

    arquivo = models.FileField(upload_to='documentos_servidores/%Y/%m/', verbose_name='Arquivo')
    data_documento = models.DateField(default=timezone.now, verbose_name='Data do Documento / Ocorrência')
    observacoes = models.TextField(blank=True, verbose_name='Observações')
    criado_em = models.DateTimeField(auto_now_add=True)
    criado_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)

    class Meta:
        verbose_name = 'Documento do Servidor'
        verbose_name_plural = 'Documentos do Servidor'
        ordering = ['-data_documento', '-criado_em']

    @property
    def rotulo_abrangencia(self):
        if self.categoria not in ('atestado', 'ausencia', 'folga'):
            return ""
        if self.abrangencia_tipo == 'tempos':
            t = float(self.quantidade_tempo)
            t_str = f"{int(t)} tempo(s)" if t == int(t) else f"{t} tempos"
            m = self.minutos_total or int(t * 50)
            return f"{t_str} ({m} min)"
        elif self.abrangencia_tipo == 'minutos':
            m = int(self.quantidade_tempo)
            t = round(m / 50.0, 1)
            t_str = f"{int(t)}" if t == int(t) else f"{t}"
            return f"{m} min ({t_str} tempo(s))"
        elif self.abrangencia_tipo == 'horas':
            h = float(self.quantidade_tempo)
            m = int(h * 60)
            t = round(m / 50.0, 1)
            t_str = f"{int(t)}" if t == int(t) else f"{t}"
            return f"{h}h ({m} min • {t_str} tempos)"
        else:
            d = float(self.quantidade_tempo)
            return f"{int(d)} dia(s)" if d == int(d) else f"{d} dia(s)"

    @property
    def tamanho_arquivo(self):
        try:
            if self.arquivo and self.arquivo.name and self.arquivo.storage.exists(self.arquivo.name):
                return self.arquivo.size
        except Exception:
            return None
        return None

    @property
    def arquivo_invalido(self):
        tam = self.tamanho_arquivo
        return tam is None or tam == 0

    def __str__(self):
        return f"{self.titulo} ({self.get_categoria_display()})"


class OcorrenciaFolgaServidor(models.Model):
    """Lançamento de direitos e uso de folgas/banco de horas do servidor."""
    TIPO_CHOICES = [
        ('credito', '➕ Crédito de Folga (Direito Adquirido)'),
        ('usufruido', '➖ Gozo de Folga (Folga Usufruída)'),
    ]
    UNIDADE_CHOICES = [
        ('tempos', 'Tempos de Aula (50 min cada)'),
        ('minutos', 'Minutos'),
        ('horas', 'Horas Cheias'),
        ('dias', 'Dias'),
    ]

    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.PositiveIntegerField()
    servidor = GenericForeignKey('content_type', 'object_id')

    tipo = models.CharField(max_length=20, choices=TIPO_CHOICES, default='credito', verbose_name='Tipo de Lançamento')
    unidade = models.CharField(max_length=20, choices=UNIDADE_CHOICES, default='dias', verbose_name='Unidade de Lançamento')
    dias = models.DecimalField(max_digits=5, decimal_places=1, default=1.0, verbose_name='Quantidade em Dias')
    tempos_aula = models.DecimalField(max_digits=5, decimal_places=1, default=0.0, verbose_name='Tempos de Aula (50 min)')
    minutos = models.IntegerField(default=0, verbose_name='Quantidade em Minutos')
    motivo = models.CharField(max_length=250, verbose_name='Motivo / Origem', help_text='Ex: Trabalho na Eleição, Reunião Extra, Gozo de Folga')
    data_ocorrencia = models.DateField(default=timezone.now, verbose_name='Data da Ocorrência')
    observacoes = models.TextField(blank=True, verbose_name='Observações')
    criado_em = models.DateTimeField(auto_now_add=True)
    criado_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)

    class Meta:
        verbose_name = 'Ocorrência de Folga do Servidor'
        verbose_name_plural = 'Ocorrências de Folgas dos Servidores'
        ordering = ['-data_ocorrencia', '-criado_em']

    @property
    def is_professor(self):
        return self.content_type.model == 'professor'

    @property
    def is_em_dias(self):
        """Retorna True quando o lançamento foi feito em dias (não deve ser convertido para tempos de aula)."""
        if self.unidade in ('dias', 'dia_inteiro'):
            return True
        if not self.is_professor:
            return True
        if not self.unidade and self.tempos_aula == 0 and self.minutos == 0:
            return True
        return False

    @property
    def quantidade_original(self):
        """Retorna a quantidade na unidade original do lançamento (usada no formulário de edição)."""
        if self.is_em_dias:
            d = float(self.dias)
            return int(d) if d == int(d) else d
        if self.unidade == 'minutos' and self.minutos > 0:
            return self.minutos
        if self.unidade == 'horas' and self.minutos > 0:
            h = round(self.minutos / 60.0, 2)
            return int(h) if h == int(h) else h
        t = float(self.tempos_aula) if self.tempos_aula > 0 else round(self.minutos / 50.0, 1)
        return int(t) if t == int(t) else t

    @property
    def rotulo_tempo(self):
        """
        Retorna formato textual respeitando estritamente a unidade de lançamento:
        - Lançamentos em dias (mesmo para professores) permanecem em dia(s), sem conversão para tempos de aula.
        - Lançamentos em tempos/minutos/horas para professores exibem tempo(s) e minutos (50 min/tempo).
        """
        if self.is_em_dias:
            d = float(self.dias)
            d_str = f"{int(d)}" if d == int(d) else f"{d:.1f}"
            return f"{d_str} dia" if d == 1 else f"{d_str} dias"

        if self.is_professor or self.tempos_aula > 0 or self.minutos > 0:
            m = self.minutos
            if m <= 0 and self.tempos_aula > 0:
                m = int(float(self.tempos_aula) * 50)

            t = float(self.tempos_aula) if self.tempos_aula > 0 else round(m / 50.0, 1)
            t_str = f"{int(t)} tempo(s)" if t == int(t) else f"{t} tempos"

            if m >= 60:
                horas = m // 60
                mins = m % 60
                hm = f"{horas}h{mins:02d}m" if mins else f"{horas}h"
                return f"{t_str} ({m} min • {hm})"
            else:
                return f"{t_str} ({m} min)"
        d = float(self.dias)
        d_str = f"{int(d)}" if d == int(d) else f"{d:.1f}"
        return f"{d_str} dia" if d == 1 else f"{d_str} dias"

    @staticmethod
    def calcular_saldos_professor(folgas):
        """
        Calcula de forma independente os saldos de um professor:
        - Dias (lançamentos com unidade em dias/dia_inteiro) -> NUNCA convertidos para tempos
        - Tempos/Minutos (lançamentos em tempos, minutos ou horas) -> NUNCA convertidos para dias
        """
        def _fmt_num(val):
            v = round(float(val), 1)
            return int(v) if v == int(v) else v

        def _get_m(f):
            if f.minutos > 0:
                return f.minutos
            if f.tempos_aula > 0:
                return int(float(f.tempos_aula) * 50)
            return 0

        fs_dias = [f for f in folgas if f.is_em_dias]
        fs_tempos = [f for f in folgas if not f.is_em_dias]

        cred_dias = round(sum(float(f.dias) for f in fs_dias if f.tipo == 'credito'), 1)
        usuf_dias = round(sum(float(f.dias) for f in fs_dias if f.tipo == 'usufruido'), 1)
        saldo_dias = round(cred_dias - usuf_dias, 1)

        cred_min = sum(_get_m(f) for f in fs_tempos if f.tipo == 'credito')
        usuf_min = sum(_get_m(f) for f in fs_tempos if f.tipo == 'usufruido')
        saldo_min = cred_min - usuf_min

        t_cred = _fmt_num(cred_min / 50.0)
        t_usuf = _fmt_num(usuf_min / 50.0)
        t_saldo_abs = _fmt_num(abs(saldo_min) / 50.0)
        t_saldo = -t_saldo_abs if saldo_min < 0 else t_saldo_abs

        return {
            'cred_dias': _fmt_num(cred_dias),
            'usuf_dias': _fmt_num(usuf_dias),
            'saldo_dias': _fmt_num(saldo_dias),
            'tem_mov_dias': len(fs_dias) > 0,
            'cred_min': cred_min,
            'usuf_min': usuf_min,
            'saldo_min': saldo_min,
            't_cred': t_cred,
            't_usuf': t_usuf,
            't_saldo': t_saldo,
            'tem_mov_tempos': len(fs_tempos) > 0,
        }

    def __str__(self):
        return f"{self.get_tipo_display()} - {self.rotulo_tempo} ({self.motivo})"


class AnotacaoServidor(models.Model):
    """Anotações e histórico de observações da pasta do servidor."""
    CATEGORIA_CHOICES = [
        ('geral', 'Observação Geral'),
        ('do', 'Publicação em Diário Oficial (D.O.)'),
        ('qualificacao', 'Qualificação / Titulação / Curso'),
        ('licenca', 'Licença / Afastamento / Atestado'),
        ('funcional', 'Evolução / Alteração Funcional'),
        ('elogio', 'Elogio / Mérito Funcional'),
        ('outro', 'Outro Registro Funcional'),
    ]

    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.PositiveIntegerField()
    servidor = GenericForeignKey('content_type', 'object_id')

    titulo = models.CharField(max_length=200, blank=True, verbose_name='Título / Assunto')
    categoria = models.CharField(max_length=30, choices=CATEGORIA_CHOICES, default='geral', verbose_name='Categoria')
    data_registro = models.DateField(default=timezone.now, verbose_name='Data da Ocorrência / Registro')
    texto = models.TextField(verbose_name='Anotação / Observação')
    criado_em = models.DateTimeField(auto_now_add=True)
    criado_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)

    class Meta:
        verbose_name = 'Anotação do Servidor'
        verbose_name_plural = 'Anotações do Servidor'
        ordering = ['-data_registro', '-criado_em']

    def __str__(self):
        t = f": {self.titulo}" if self.titulo else ""
        return f"Anotação {self.data_registro.strftime('%d/%m/%Y')}{t}"
