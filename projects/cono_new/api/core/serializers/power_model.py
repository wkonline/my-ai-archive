from rest_framework import serializers

from cono import models


class PowerTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = models.PowerType
        fields = '__all__'


class PowerMultiRuleSerializer(serializers.ModelSerializer):
    class Meta:
        model = models.PowerMultiRule
        fields = '__all__'

    def validate(self, attrs):
        min_count = attrs.get('min_count', getattr(self.instance, 'min_count', 1))
        max_count = attrs.get('max_count', getattr(self.instance, 'max_count', 99))
        if max_count < min_count:
            raise serializers.ValidationError({'max_count': '最大数量不能小于最小数量'})
        return attrs


class PowerRatingSerializer(serializers.ModelSerializer):
    class Meta:
        model = models.PowerRating
        fields = '__all__'


class PowerTopologySerializer(serializers.ModelSerializer):
    class Meta:
        model = models.PowerTopology
        fields = '__all__'


class PowerControlModeSerializer(serializers.ModelSerializer):
    class Meta:
        model = models.PowerControlMode
        fields = '__all__'


class PowerOutputParameterSerializer(serializers.ModelSerializer):
    class Meta:
        model = models.PowerOutputParameter
        fields = '__all__'


class PowerRegulationModeSerializer(serializers.ModelSerializer):
    class Meta:
        model = models.PowerRegulationMode
        fields = '__all__'


class PowerIndustrySerializer(serializers.ModelSerializer):
    class Meta:
        model = models.PowerIndustry
        fields = '__all__'


class PowerIndustryAttachmentSerializer(serializers.ModelSerializer):
    industry_name = serializers.CharField(source='industry.name', read_only=True)
    industry_code = serializers.CharField(source='industry.code', read_only=True)

    class Meta:
        model = models.PowerIndustryAttachment
        fields = '__all__'

    def validate_code(self, value):
        text = str(value).strip()
        if not text.isdigit() or len(text.zfill(2)) != 2:
            raise serializers.ValidationError('附件编码必须是两位数字')
        return text.zfill(2)


class PowerModelRuleSerializer(serializers.ModelSerializer):
    class Meta:
        model = models.PowerModelRule
        fields = '__all__'

    def validate(self, attrs):
        is_encoded = attrs.get('is_encoded', getattr(self.instance, 'is_encoded', True))
        sequence = attrs.get('sequence', getattr(self.instance, 'sequence', None))
        if is_encoded and not sequence:
            raise serializers.ValidationError({'sequence': '进入型号的字段必须填写顺序'})
        return attrs


class PowerModelRuleVersionListSerializer(serializers.ModelSerializer):
    created_by_name = serializers.CharField(source='created_by.username', read_only=True)

    class Meta:
        model = models.PowerModelRuleVersion
        fields = ('id', 'version_no', 'is_current', 'change_note', 'created_by_name', 'created_at')


class PowerModelRuleVersionSerializer(serializers.ModelSerializer):
    created_by_name = serializers.CharField(source='created_by.username', read_only=True)

    class Meta:
        model = models.PowerModelRuleVersion
        fields = '__all__'


class PowerModelRecordListSerializer(serializers.ModelSerializer):
    rule_version_no = serializers.CharField(source='rule_version.version_no', read_only=True)
    created_by_name = serializers.CharField(source='created_by.username', read_only=True)

    class Meta:
        model = models.PowerModelRecord
        fields = (
            'id', 'model_code', 'industry_code', 'rule_version_no',
            'created_by_name', 'created_at', 'remark', 'source',
        )


class PowerModelRecordSerializer(serializers.ModelSerializer):
    rule_version_no = serializers.CharField(source='rule_version.version_no', read_only=True)
    created_by_name = serializers.CharField(source='created_by.username', read_only=True)

    class Meta:
        model = models.PowerModelRecord
        fields = '__all__'


class PowerModelAuditLogSerializer(serializers.ModelSerializer):
    operator_name = serializers.CharField(source='operator.username', read_only=True)

    class Meta:
        model = models.PowerModelAuditLog
        fields = '__all__'
