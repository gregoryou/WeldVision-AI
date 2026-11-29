import csv
import io
import zipfile
import numpy as np
import pytest
from weldvision.core import (Project, Sample, STATUS_APPROVED, STATUS_REVIEW, image_write,
                             save_project, load_project, weld_group_totals, weld_totals_csv, FIELDS)
from weldvision.excel_export import export_xlsx


def make_project(tmp_path):
    path = tmp_path / 'joint.png'
    image_write(path, np.zeros((40, 60, 3), np.uint8))
    a = Sample.from_file(path)
    a.cal_points = [[0,0],[20,0],[0,20]]
    a.recalc_scale()
    p = Project([a])
    b = p.add_weld(a)
    return p, a, b


def test_independent_masks_and_group_total(tmp_path):
    p, a, b = make_project(tmp_path)
    assert a.image_path == b.image_path
    assert b.calibration_matrix() == a.calibration_matrix()
    assert a.uid != b.uid and a.image_group == b.image_group
    assert b.roi() is None and b.mask_png is None
    ma = np.zeros(a.dimensions, np.uint8)
    mb = ma.copy()
    ma[0:10,0:10] = 255
    mb[0:10,20:30] = 255
    a.set_mask('mask', ma)
    assert weld_group_totals(p.samples)[0]['status_sumy'] == 'incomplete'
    b.set_mask('mask', mb)
    a.state = b.state = STATUS_APPROVED
    row = weld_group_totals(p.samples)[0]
    assert row['status_sumy'] == 'approved'
    assert row['pole_mm2'] == pytest.approx(50.)
    assert row['objetosc_cm3_m'] == pytest.approx(50.)
    mb[0,0] = 255
    b.set_mask('mask', mb)
    row = weld_group_totals(p.samples)[0]
    assert row['status_sumy'] == 'overlap'
    assert row['piksele_nakladania'] == 1
    assert row['pole_mm2'] is None
    assert np.count_nonzero(a.mask()) == 100


def test_calibration_propagates_and_project_roundtrip(tmp_path):
    p,a,b = make_project(tmp_path)
    b.state = STATUS_APPROVED
    a.cal_points = [[0,0],[10,0],[0,10]]
    a.recalc_scale()
    p.sync_weld_calibration(a)
    assert b.calibration_matrix() == a.calibration_matrix()
    assert b.state == STATUS_REVIEW
    path = tmp_path / 'joint.weldproj'
    save_project(p,path)
    with zipfile.ZipFile(path) as z:
        assert len([n for n in z.namelist() if n.startswith('images/')]) == 1
    q = load_project(path)
    try:
        assert q.samples[0].image_path == q.samples[1].image_path
        assert len(q.welds_for(q.samples[0])) == 2
        assert q.samples[0].calibration_matrix() == q.samples[1].calibration_matrix()
        assert q.samples[1].weld_number == 2
    finally:
        q.close()
    row = next(csv.DictReader(io.StringIO(weld_totals_csv(p.samples).decode('utf-8-sig')),delimiter=';'))
    assert row['liczba_spoin'] == '2'
    xlsx = tmp_path / 'totals.xlsx'
    export_xlsx(xlsx, p.samples, FIELDS)
    with zipfile.ZipFile(xlsx) as z:
        assert 'xl/worksheets/sheet4.xml' in z.namelist()
        assert b'pole_mm2' in z.read('xl/worksheets/sheet4.xml')
