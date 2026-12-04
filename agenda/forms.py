"""Formulários do app agenda"""
from django import forms
from django.utils import timezone
from .models import RegistroPresenca, ReservaAuditorio, AgendaAtendimentoProfessor


def aplicar_estilo_campos(form_instance):
    """Aplica classes CSS form-control e form-select a todos os campos do formulário."""
    for field in form_instance.fields.values():
        if isinstance(field.widget, (forms.Select, forms.SelectMultiple)):
            if 'class' not in field.widget.attrs:
                field.widget.attrs['class'] = 'form-select'
        elif not isinstance(field.widget, (forms.CheckboxInput, forms.CheckboxSelectMultiple)):
            existing = field.widget.attrs.get('class', '')
            if 'form-control' not in existing:
                field.widget.attrs['class'] = (existing + ' form-control').strip()


class RegistroPresencaForm(forms.ModelForm):
    class Meta:
        model = RegistroPresenca
        fields = [
            'tipo_funcionario', 'professor_id', 'administrativo_id', 'terceirizado_id',
            'data', 'tipo', 'hora_chegada', 'hora_saida',
            'justificado', 'lancar_banco_horas', 'unidade_tempo', 'quantidade_tempo', 'dias_banco_horas',
            'motivo', 'observacoes',
        ]
        widgets = {
            'data': forms.DateInput(attrs={'type': 'date', 'id': 'id_data_presenca'}, format='%Y-%m-%d'),
            'hora_chegada': forms.TimeInput(attrs={'type': 'time', 'id': 'id_hora_chegada'}),
            'hora_saida': forms.TimeInput(attrs={'type': 'time', 'id': 'id_hora_saida'}),
            'unidade_tempo': forms.Select(attrs={'id': 'id_unidade_tempo'}),
            'quantidade_tempo': forms.NumberInput(attrs={'step': 'any', 'min': '0.1', 'id': 'id_quantidade_tempo'}),
            'dias_banco_horas': forms.NumberInput(attrs={'step': 'any', 'min': '0.01', 'id': 'id_dias_banco_horas'}),
            'motivo': forms.TextInput(attrs={'id': 'id_motivo_presenca', 'placeholder': 'Motivo da ocorrência'}),
            'observacoes': forms.Textarea(attrs={'rows': 2, 'id': 'id_obs_presenca'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['data'].initial = timezone.now().date()
        self.fields['data'].input_formats = ['%Y-%m-%d']
        self.fields['professor_id'].required = False
        self.fields['administrativo_id'].required = False
        self.fields['terceirizado_id'].required = False
        aplicar_estilo_campos(self)

    def clean(self):
        cleaned = super().clean()
        tipo = cleaned.get('tipo_funcionario')
        if tipo == 'professor' and not cleaned.get('professor_id'):
            raise forms.ValidationError('Selecione o professor.')
        if tipo == 'administrativo' and not cleaned.get('administrativo_id'):
            raise forms.ValidationError('Selecione o funcionário administrativo.')
        if tipo == 'terceirizado' and not cleaned.get('terceirizado_id'):
            raise forms.ValidationError('Selecione o funcionário terceirizado.')
        return cleaned


class ReservaAuditorioForm(forms.ModelForm):
    class Meta:
        model = ReservaAuditorio
        fields = [
            'titulo', 'tipo', 'descricao',
            'data', 'hora_inicio', 'hora_fim',
            'responsavel', 'turma_publico', 'capacidade_prevista',
            'status', 'observacoes',
        ]
        widgets = {
            'data': forms.DateInput(attrs={'type': 'date', 'id': 'id_data_reserva'}, format='%Y-%m-%d'),
            'hora_inicio': forms.TimeInput(attrs={'type': 'time', 'id': 'id_hora_inicio_r'}),
            'hora_fim': forms.TimeInput(attrs={'type': 'time', 'id': 'id_hora_fim_r'}),
            'titulo': forms.TextInput(attrs={'id': 'id_titulo_reserva', 'placeholder': 'Nome do evento / atividade'}),
            'responsavel': forms.TextInput(attrs={'id': 'id_responsavel', 'placeholder': 'Nome do responsável'}),
            'turma_publico': forms.TextInput(attrs={'id': 'id_turma', 'placeholder': 'Ex: Turma A, EJA Noturno...'}),
            'descricao': forms.Textarea(attrs={'rows': 3, 'id': 'id_descricao_reserva'}),
            'observacoes': forms.Textarea(attrs={'rows': 2, 'id': 'id_obs_reserva'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['data'].initial = timezone.now().date()
        self.fields['data'].input_formats = ['%Y-%m-%d']
        aplicar_estilo_campos(self)

    def clean(self):
        cleaned = super().clean()
        data = cleaned.get('data')
        inicio = cleaned.get('hora_inicio')
        fim = cleaned.get('hora_fim')

        if inicio and fim and inicio >= fim:
            raise forms.ValidationError('O horário de início deve ser anterior ao horário de fim.')

        # Verifica conflito de horário no auditório
        if data and inicio and fim:
            conflito_qs = ReservaAuditorio.objects.filter(
                data=data,
                status__in=['confirmada', 'pendente'],
                hora_inicio__lt=fim,
                hora_fim__gt=inicio,
            )
            if self.instance.pk:
                conflito_qs = conflito_qs.exclude(pk=self.instance.pk)
            if conflito_qs.exists():
                conflito = conflito_qs.first()
                raise forms.ValidationError(
                    f'Conflito de horário! O auditório já está reservado para "{conflito.titulo}" '
                    f'das {conflito.hora_inicio:%H:%M} às {conflito.hora_fim:%H:%M}.'
                )
        return cleaned


class AgendamentoPublicoAuditorioForm(forms.ModelForm):
    """
    Formulário para agendamento público do auditório.
    Valida horários, impede conflitos/concomitância e coleta dados do solicitante.
    """
    contato = forms.CharField(
        label='Telefone / WhatsApp de Contato *',
        max_length=50,
        required=True,
        widget=forms.TextInput(attrs={
            'id': 'id_publico_contato',
            'placeholder': '(21) 99999-9999',
            'autocomplete': 'tel'
        })
    )

    class Meta:
        model = ReservaAuditorio
        fields = [
            'titulo', 'tipo', 'data', 'hora_inicio', 'hora_fim',
            'responsavel', 'turma_publico', 'capacidade_prevista', 'descricao'
        ]
        widgets = {
            'titulo': forms.TextInput(attrs={
                'id': 'id_publico_titulo',
                'placeholder': 'Ex: Reunião Pedagógica, Oficina de Artes, Palestra...'
            }),
            'data': forms.DateInput(attrs={
                'type': 'date',
                'id': 'id_publico_data'
            }, format='%Y-%m-%d'),
            'hora_inicio': forms.TimeInput(attrs={
                'type': 'time',
                'id': 'id_publico_hora_inicio'
            }),
            'hora_fim': forms.TimeInput(attrs={
                'type': 'time',
                'id': 'id_publico_hora_fim'
            }),
            'responsavel': forms.TextInput(attrs={
                'id': 'id_publico_responsavel',
                'placeholder': 'Seu nome completo'
            }),
            'turma_publico': forms.TextInput(attrs={
                'id': 'id_publico_turma',
                'placeholder': 'Ex: EJA Módulo II, Professores, Comunidade...'
            }),
            'capacidade_prevista': forms.NumberInput(attrs={
                'id': 'id_publico_capacidade',
                'placeholder': 'Ex: 30',
                'min': '1'
            }),
            'descricao': forms.Textarea(attrs={
                'rows': 3,
                'id': 'id_publico_descricao',
                'placeholder': 'Descreva a atividade e recursos necessários (projetor, som, microfone, ar condicionado)...'
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['data'].initial = timezone.now().date()
        self.fields['data'].input_formats = ['%Y-%m-%d']
        self.fields['turma_publico'].required = False
        self.fields['capacidade_prevista'].required = False
        self.fields['descricao'].required = False
        aplicar_estilo_campos(self)

    def clean_data(self):
        data = self.cleaned_data.get('data')
        if data and data < timezone.now().date():
            raise forms.ValidationError('A data do agendamento não pode ser no passado.')
        return data

    def clean(self):
        cleaned = super().clean()
        data = cleaned.get('data')
        inicio = cleaned.get('hora_inicio')
        fim = cleaned.get('hora_fim')

        if inicio and fim:
            if inicio >= fim:
                raise forms.ValidationError('O horário de início deve ser anterior ao horário de término.')

        # Validação estrita de não-concomitância (sem sobreposição de horários)
        if data and inicio and fim:
            conflitos = ReservaAuditorio.objects.filter(
                data=data,
                status__in=['confirmada', 'pendente'],
                hora_inicio__lt=fim,
                hora_fim__gt=inicio,
            )
            if self.instance.pk:
                conflitos = conflitos.exclude(pk=self.instance.pk)

            if conflitos.exists():
                c = conflitos.first()
                raise forms.ValidationError(
                    f'Horário indisponível! O auditório já está agendado em {data.strftime("%d/%m/%Y")} '
                    f'das {c.hora_inicio:%H:%M} às {c.hora_fim:%H:%M} para "{c.titulo}" ({c.responsavel}). '
                    f'Por favor, escolha outro horário ou dia.'
                )
        return cleaned

    def save(self, commit=True):
        reserva = super().save(commit=False)
        contato = self.cleaned_data.get('contato', '').strip()
        obs_linhas = []
        if contato:
            obs_linhas.append(f"Contato: {contato}")
        obs_linhas.append("Agendado via Link Público.")
        if reserva.observacoes:
            obs_linhas.append(reserva.observacoes)
        reserva.observacoes = "\n".join(obs_linhas)
        reserva.status = 'confirmada'
        if commit:
            reserva.save()
        return reserva


class AgendaAtendimentoProfessorForm(forms.ModelForm):
    """
    Formulário para cadastrar ou editar Ausências e Reposições de Aulas dos Professores.
    Inclui suporte a repetição semanal opcional (para quando o professor não atende em um dia fixo do mês).
    """
    repetir_semanalmente = forms.BooleanField(
        required=False,
        initial=False,
        label='Repetir semanalmente neste mesmo dia da semana',
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input', 'id': 'id_repetir_semanalmente'})
    )
    repetir_ate_data = forms.DateField(
        required=False,
        label='Repetir até a data',
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control', 'id': 'id_repetir_ate_data'}, format='%Y-%m-%d')
    )

    class Meta:
        model = AgendaAtendimentoProfessor
        fields = [
            'tipo', 'professor', 'nome_professor', 'disciplina',
            'data', 'hora_inicio', 'hora_fim',
            'titulo', 'observacoes', 'visivel_totem'
        ]
        widgets = {
            'tipo': forms.Select(attrs={'id': 'id_tipo_atend'}),
            'professor': forms.Select(attrs={'id': 'id_professor_atend'}),
            'nome_professor': forms.TextInput(attrs={
                'id': 'id_nome_professor_atend',
                'placeholder': 'Ex: Prof. Vitor, Prof. Fernando, Prof.ª Viviane'
            }),
            'disciplina': forms.TextInput(attrs={
                'id': 'id_disciplina_atend',
                'placeholder': 'Ex: Matemática, Filosofia & Sociologia, História'
            }),
            'data': forms.DateInput(attrs={'type': 'date', 'id': 'id_data_atend'}, format='%Y-%m-%d'),
            'hora_inicio': forms.TimeInput(attrs={'type': 'time', 'id': 'id_hora_inicio_atend'}, format='%H:%M'),
            'hora_fim': forms.TimeInput(attrs={'type': 'time', 'id': 'id_hora_fim_atend'}, format='%H:%M'),
            'titulo': forms.TextInput(attrs={
                'id': 'id_titulo_atend',
                'placeholder': 'Gerado automaticamente se deixado em branco'
            }),
            'observacoes': forms.Textarea(attrs={
                'rows': 2,
                'id': 'id_observacoes_atend',
                'placeholder': 'Detalhes opcionais (Ex: Atendimento antecipado / Reposição referente ao dia...)'
            }),
            'visivel_totem': forms.CheckboxInput(attrs={'class': 'form-check-input', 'id': 'id_visivel_totem'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['data'].initial = timezone.now().date()
        self.fields['data'].input_formats = ['%Y-%m-%d', '%d/%m/%Y']
        self.fields['repetir_ate_data'].input_formats = ['%Y-%m-%d', '%d/%m/%Y']
        self.fields['hora_inicio'].initial = '08:50'
        self.fields['hora_inicio'].input_formats = ['%H:%M', '%H:%M:%S']
        self.fields['hora_fim'].input_formats = ['%H:%M', '%H:%M:%S']
        self.fields['professor'].required = False
        self.fields['disciplina'].required = False
        self.fields['hora_fim'].required = False
        self.fields['titulo'].required = False
        self.fields['observacoes'].required = False
        aplicar_estilo_campos(self)


