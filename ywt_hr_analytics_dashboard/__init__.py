# -*- coding: utf-8 -*-
from . import controllers
from . import models

ATTRITION_TYPES = {
    'hr.departure_fired': 'involuntary',
    'hr.departure_resigned': 'voluntary',
    'hr.departure_retired': 'other',
}


DEFAULT_BANDS = {
    'tenure_band_ids': ('band_tenure_1', 'band_tenure_3', 'band_tenure_5', 'band_tenure_10'),
    'age_band_ids': ('band_age_25', 'band_age_35', 'band_age_45', 'band_age_55'),
}


def post_init_hook(env):
    """Classify the standard departure reasons and select the default band tags."""
    for xmlid, attrition_type in ATTRITION_TYPES.items():
        reason = env.ref(xmlid, raise_if_not_found=False)
        if reason:
            reason.ywt_attrition_type = attrition_type
    params = env['ir.config_parameter'].sudo()
    for key, xmlids in DEFAULT_BANDS.items():
        key = 'ywt_hr_analytics_dashboard.' + key
        if not params.get_param(key):
            bands = [env.ref('ywt_hr_analytics_dashboard.' + xmlid, raise_if_not_found=False) for xmlid in xmlids]
            params.set_param(key, ','.join(str(b.id) for b in bands if b))
