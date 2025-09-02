from src.matching import normalize
import pandas as pd

def test_normalize_phone():
    df = pd.DataFrame({'phone': ['555-0101', '(555) 0202', None]})
    out = normalize(df)
    assert out.loc[0, 'phone_norm'] == '5550101'
    assert out.loc[1, 'phone_norm'] == '5550202'
