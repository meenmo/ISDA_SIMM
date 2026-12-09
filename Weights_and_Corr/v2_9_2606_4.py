# The parameters below can be found in ISDA-SIMM_v2.92606_PUBLIC.pdf
# (ISDA SIMM Methodology, version 2.9+2606.4, 07 October 2026; effective 5 December 2026)

# p.15, 33
## Regular/Low Vol Currency Buckets
reg_vol_ccy_bucket = ['USD', 'EUR', 'GBP', 'CHF', 'AUD', 'NZD', 'CAD', 'SEK', 'NOK', 'DKK', 'HKD', 'KRW', 'SGD', 'TWD', 'CNY']
low_vol_ccy_bucket = ['JPY']

## table1: Risk Weights for Regular/Low/High Vol Currency Bucket Respectively
reg_vol_rw = {
    '2w'  : 100,
    '1m'  : 93,
    '3m'  : 83,
    '6m'  : 68,
    '1y'  : 60,
    '2y'  : 57,
    '3y'  : 54,
    '5y'  : 51,
    '10y' : 49,
    '15y' : 51,
    '20y' : 54,
    '30y' : 63,
}

low_vol_rw = {
    '2w'  : 21,
    '1m'  : 22,
    '3m'  : 12,
    '6m'  : 11,
    '1y'  : 15,
    '2y'  : 21,
    '3y'  : 23,
    '5y'  : 25,
    '10y' : 26,
    '15y' : 24,
    '20y' : 26,
    '30y' : 28,
}

high_vol_rw = {
    '2w'  : 306,
    '1m'  : 61,
    '3m'  : 56,
    '6m'  : 74,
    '1y'  : 92,
    '2y'  : 95,
    '3y'  : 96,
    '5y'  : 94,
    '10y' : 99,
    '15y' : 95,
    '20y' : 97,
    '30y' : 95,
}

## Risk Weights for Any Currency's Inflation Rate/Cross-Currency Basis Swap Spread
inflation_rw = 46
ccy_basis_swap_spread_rw = 21

# p.15, 34: The Historical Volatility Ratio for the Interest Rate Risk Class
ir_hvr = 0.80

# p.15, 35: The Vega Risk Weight for the Interest Rate Risk Class
ir_vrw = 0.17

# p.16, 36: IR - Correlations
## Correlations for Aggregated Weighted Sensitivities/Risk Exposures
ir_corr = list(
    zip(
        [1.00, 0.72, 0.64, 0.53, 0.38, 0.28, 0.24, 0.20, 0.17, 0.15, 0.13, 0.11],
        [0.72, 1.00, 0.82, 0.66, 0.48, 0.36, 0.31, 0.27, 0.22, 0.17, 0.15, 0.13],
        [0.64, 0.82, 1.00, 0.89, 0.69, 0.55, 0.49, 0.43, 0.36, 0.30, 0.26, 0.25],
        [0.53, 0.66, 0.89, 1.00, 0.85, 0.74, 0.67, 0.60, 0.52, 0.47, 0.44, 0.42],
        [0.38, 0.48, 0.69, 0.85, 1.00, 0.95, 0.89, 0.82, 0.73, 0.68, 0.63, 0.61],
        [0.28, 0.36, 0.55, 0.74, 0.95, 1.00, 0.96, 0.92, 0.84, 0.79, 0.74, 0.72],
        [0.24, 0.31, 0.49, 0.67, 0.89, 0.96, 1.00, 0.97, 0.90, 0.85, 0.80, 0.78],
        [0.20, 0.27, 0.43, 0.60, 0.82, 0.92, 0.97, 1.00, 0.96, 0.92, 0.88, 0.86],
        [0.17, 0.22, 0.36, 0.52, 0.73, 0.84, 0.90, 0.96, 1.00, 0.98, 0.95, 0.95],
        [0.15, 0.17, 0.30, 0.47, 0.68, 0.79, 0.85, 0.92, 0.98, 1.00, 0.98, 0.97],
        [0.13, 0.15, 0.26, 0.44, 0.63, 0.74, 0.80, 0.88, 0.95, 0.98, 1.00, 0.99],
        [0.11, 0.13, 0.25, 0.42, 0.61, 0.72, 0.78, 0.86, 0.95, 0.97, 0.99, 1.00],
    )
)
## The Correlation between any two sub-curves of the same currency
sub_curves_corr = 0.972
inflation_corr  = 0.44
ccy_basis_spread_corr = -0.09

# p.16, 37: The parameter for aggregating across different currencies
ir_gamma_diff_ccy = 0.30

# p.17, 39: Risk Weights for Credit Qualifying
creditQ_rw = {
    1:  68,
    2:  75,
    3:  75,
    4:  47,
    5:  53,
    6:  44,
    7:  182,
    8:  255,
    9:  130,
    10: 207,
    11: 345,
    12: 200,
    0:  345, # Residual
}

# p.18, 40: Vega Risk Weight for Credit Qualifying
creditQ_vrw = 0.44

# p.18, 41: Base Correlation Weight
base_corr_weight = 9.7

# p.18, 42: Credit Qualifying Correlations
# aggregate sensitivities for same issuer, aggregate sensitivities for different issuer, residual bucket, Base corr across different index families
creditQ_corr = [0.92,0.45,0.5,0.12]

# p.18, 43: Correlations for sensitivity/risk exposure pairs across diffrent non-residual buckets
creditQ_corr_non_res = list(
    zip(
        [1.00, 0.40, 0.40, 0.38, 0.38, 0.38, 0.41, 0.29, 0.35, 0.36, 0.31, 0.36],
        [0.40, 1.00, 0.45, 0.44, 0.43, 0.45, 0.41, 0.31, 0.39, 0.40, 0.35, 0.38],
        [0.40, 0.45, 1.00, 0.47, 0.46, 0.49, 0.42, 0.31, 0.42, 0.42, 0.37, 0.41],
        [0.38, 0.44, 0.47, 1.00, 0.46, 0.50, 0.41, 0.29, 0.40, 0.41, 0.36, 0.40],
        [0.38, 0.43, 0.46, 0.46, 1.00, 0.48, 0.40, 0.28, 0.39, 0.39, 0.36, 0.40],
        [0.38, 0.45, 0.49, 0.50, 0.48, 1.00, 0.42, 0.29, 0.40, 0.41, 0.37, 0.43],
        [0.41, 0.41, 0.42, 0.41, 0.40, 0.42, 1.00, 0.29, 0.37, 0.39, 0.34, 0.36],
        [0.29, 0.31, 0.31, 0.29, 0.28, 0.29, 0.29, 1.00, 0.28, 0.28, 0.24, 0.28],
        [0.35, 0.39, 0.42, 0.40, 0.39, 0.40, 0.37, 0.28, 1.00, 0.36, 0.32, 0.35],
        [0.36, 0.40, 0.42, 0.41, 0.39, 0.41, 0.39, 0.28, 0.36, 1.00, 0.32, 0.39],
        [0.31, 0.35, 0.37, 0.36, 0.36, 0.37, 0.34, 0.24, 0.32, 0.32, 1.00, 0.32],
        [0.36, 0.38, 0.41, 0.40, 0.40, 0.43, 0.36, 0.28, 0.35, 0.39, 0.32, 1.00],
    )
)
# p.19, 46: Risk Weights for Credit Non-Qualifying
creiditNonQ_rw = {
    1: 210,
    2: 2700,
    0: 2700, # Residual
}

# p.19, 47: Vega Risk Weight for Credit Non-Qualifying
creditNonQ_vrw = 0.44

# p.19, 48: Credit Non-Qualifying Correlations
creditNonQ_corr = [0.85,0.50,0.5]

# p.19, 49: Correlation between non-residual bucket
cr_gamma_diff_ccy = 0.78

# p.21, 56: Risk Weights for Equity Risk Class
equity_rw = {
    1:  29,
    2:  33,
    3:  32,
    4:  32,
    5:  24,
    6:  26,
    7:  27,
    8:  31,
    9:  35,
    10: 44,
    11: 16,
    12: 16,
    0:  44, # Residual
}

# p.21, 57: Historical Volatility Ratio for Equity Risk Class
equity_hvr = 0.55

# p.21, 58: Vega Risk Weight for Equity Risk Class
equity_vrw = 0.29
equity_vrw_bucket_12 = 0.73

# p.21, 59: Correlations for Equity Risk Class
equity_corr = {
    1:  0.14,
    2:  0.18,
    3:  0.26,
    4:  0.20,
    5:  0.19,
    6:  0.27,
    7:  0.28,
    8:  0.30,
    9:  0.20,
    10: 0.20,
    11: 0.41,
    12: 0.41,
    0:  0,   # Residual
}

# p.21-22, 60: Correlations for sensitivity/risk exposure pairs across diffrent non-residual buckets
equity_corr_non_res = list(
    zip(
        [1.00, 0.15, 0.17, 0.15, 0.11, 0.13, 0.13, 0.13, 0.15, 0.10, 0.16, 0.16],
        [0.15, 1.00, 0.20, 0.17, 0.11, 0.15, 0.15, 0.15, 0.18, 0.11, 0.18, 0.18],
        [0.17, 0.20, 1.00, 0.19, 0.12, 0.16, 0.19, 0.15, 0.20, 0.12, 0.19, 0.19],
        [0.15, 0.17, 0.19, 1.00, 0.14, 0.19, 0.18, 0.19, 0.17, 0.15, 0.23, 0.23],
        [0.11, 0.11, 0.12, 0.14, 1.00, 0.21, 0.20, 0.22, 0.10, 0.18, 0.25, 0.25],
        [0.13, 0.15, 0.16, 0.19, 0.21, 1.00, 0.25, 0.27, 0.14, 0.22, 0.32, 0.32],
        [0.13, 0.15, 0.19, 0.18, 0.20, 0.25, 1.00, 0.25, 0.14, 0.21, 0.30, 0.30],
        [0.13, 0.15, 0.15, 0.19, 0.22, 0.27, 0.25, 1.00, 0.13, 0.22, 0.33, 0.33],
        [0.15, 0.18, 0.20, 0.17, 0.10, 0.14, 0.14, 0.13, 1.00, 0.10, 0.16, 0.16],
        [0.10, 0.11, 0.12, 0.15, 0.18, 0.22, 0.21, 0.22, 0.10, 1.00, 0.24, 0.24],
        [0.16, 0.18, 0.19, 0.23, 0.25, 0.32, 0.30, 0.33, 0.16, 0.24, 1.00, 0.41],
        [0.16, 0.18, 0.19, 0.23, 0.25, 0.32, 0.30, 0.33, 0.16, 0.24, 0.41, 1.00],
    )
)

# p.23, 61: Risk Weights for Commodity Risk Class
commodity_rw = {
    1:  22,
    2:  23,
    3:  23,
    4:  23,
    5:  27,
    6:  25,
    7:  30,
    8:  32,
    9:  32,
    10: 55,
    11: 20,
    12: 22,
    13: 14,
    14: 17,
    15: 10,
    16: 55,
    17: 16,
}

# p.23, 62: Historical Volatility Ratio for Commodity Risk Class
commodity_hvr = 0.75

# p.23, 63: Vega Risk Weight for Commodity Risk Class
commodity_vrw = 0.35

# p.23-24, 64: Correlations for Commodity Risk Class
commodity_corr = {
    1:  0.76,
    2:  0.96,
    3:  0.98,
    4:  0.98,
    5:  0.98,
    6:  0.92,
    7:  0.92,
    8:  0.40,
    9:  0.59,
    10: 0.56,
    11: 0.62,
    12: 0.71,
    13: 0.62,
    14: 0.18,
    15: 0.20,
    16: 0.00,
    17: 0.31,
}

# p.24, 65: Correlations for sensitivity/risk exposure pairs across diffrent non-residual buckets
commodity_corr_non_res = list(
    zip(
        [1.00, 0.34, 0.29, 0.35, 0.36, 0.19, 0.58, 0.11, 0.34, 0.14, 0.07, 0.08, 0.27, 0.12, 0.01, 0.00, 0.22],
        [0.34, 1.00, 0.94, 0.93, 0.90, 0.20, 0.36, 0.14, 0.16, 0.14, 0.39, 0.24, 0.35, 0.20, 0.14, 0.00, 0.60],
        [0.29, 0.94, 1.00, 0.92, 0.87, 0.16, 0.35, 0.11, 0.13, 0.17, 0.38, 0.22, 0.36, 0.22, 0.12, 0.00, 0.62],
        [0.35, 0.93, 0.92, 1.00, 0.84, 0.25, 0.38, 0.18, 0.17, 0.17, 0.35, 0.21, 0.36, 0.18, 0.10, 0.00, 0.61],
        [0.36, 0.90, 0.87, 0.84, 1.00, 0.13, 0.41, 0.12, 0.17, 0.17, 0.39, 0.24, 0.35, 0.21, 0.12, 0.00, 0.59],
        [0.19, 0.20, 0.16, 0.25, 0.13, 1.00, 0.28, 0.57, 0.13, 0.05, 0.19, 0.10, 0.17, 0.01, 0.05, 0.00, 0.25],
        [0.58, 0.36, 0.35, 0.38, 0.41, 0.28, 1.00, 0.17, 0.52, 0.03, 0.07, 0.10, 0.28, 0.14, 0.02, 0.00, 0.34],
        [0.11, 0.14, 0.11, 0.18, 0.12, 0.57, 0.17, 1.00, 0.14, 0.01, 0.13, 0.03, 0.12, 0.04, 0.00, 0.00, 0.21],
        [0.34, 0.16, 0.13, 0.17, 0.17, 0.13, 0.52, 0.14, 1.00, 0.00, 0.13, 0.07, 0.16, 0.07, 0.02, 0.00, 0.17],
        [0.14, 0.14, 0.17, 0.17, 0.17, 0.05, 0.03, 0.01, 0.00, 1.00, 0.16, 0.16, 0.10, 0.07, 0.02, 0.00, 0.12],
        [0.07, 0.39, 0.38, 0.35, 0.39, 0.19, 0.07, 0.13, 0.13, 0.16, 1.00, 0.40, 0.25, 0.18, 0.16, 0.00, 0.38],
        [0.08, 0.24, 0.22, 0.21, 0.24, 0.10, 0.10, 0.03, 0.07, 0.16, 0.40, 1.00, 0.19, 0.17, 0.16, 0.00, 0.22],
        [0.27, 0.35, 0.36, 0.36, 0.35, 0.17, 0.28, 0.12, 0.16, 0.10, 0.25, 0.19, 1.00, 0.18, 0.08, 0.00, 0.35],
        [0.12, 0.20, 0.22, 0.18, 0.21, 0.01, 0.14, 0.04, 0.07, 0.07, 0.18, 0.17, 0.18, 1.00, 0.12, 0.00, 0.19],
        [0.01, 0.14, 0.12, 0.10, 0.12, 0.05, 0.02, 0.00, 0.02, 0.02, 0.16, 0.16, 0.08, 0.12, 1.00, 0.00, 0.14],
        [0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 1.00, 0.00],
        [0.22, 0.60, 0.62, 0.61, 0.59, 0.25, 0.34, 0.21, 0.17, 0.12, 0.38, 0.22, 0.35, 0.19, 0.14, 0.00, 1.00],
    )
)

# p.25, 67: The group of high FX volatility currencies
high_vol_currency_group = [
    'KRW', 'ZAR', 'PLN', 'TRY', 'HUF', 'ARS', 'AMD', 'BYN', 'CDF', 'EGP', 'ETB', 'GHS', 'IRR', 'ISK', 'KPW', 'KZT',
    'LBP', 'LSL', 'LYD', 'MVR', 'MWK', 'NAD', 'NGN', 'RWF', 'SDG', 'SLE', 'SRD', 'SSP', 'SYP', 'SZL', 'TMT', 'UAH',
    'VES', 'XCG', 'ZMW', 'ZWG', 'ZWL',
]

# p.25, 69: Risk Weights for a currency depends on the group of the calculation currency
fx_rw = {
    "Regular": {
        "Regular": 7.2,
        "High":    11.3,
    },
    "High": {
        "Regular": 11.3,
        "High":    8.4,
    }
}

# p.25, 70: Historical Volatility Ratio for FX Risk Class
fx_hvr = 0.66

# p.25, 71: Vega Risk Weight for FX Risk Class
fx_vrw = 0.33

# p.25, 72: Correlations for FX
## Regular Vol FX Group
fx_reg_vol_corr = {
    "Regular": {
        "Regular": 0.50,
        "High":    0.32,
    },
    "High": {
        "Regular": 0.32,
        "High":    0.21,
    }
}

# p.26, 72: Correlations for FX Risk Factor
# High Vol FX Group
fx_high_vol_corr = {
    "Regular": {
        "Regular": 0.79,
        "High":    0.63,
    },
    "High": {
        "Regular": 0.63,
        "High":    0.50,
    }
}

# p.26, 73: Correlations for FX Volatility&Curvature Risk Factor
fx_vega_corr = 0.5

# p.27, 74&75: Delta Concentration Thresholds for Interest Rate Risk
ir_delta_CT = {
    'Others' : 17,   # All other currencies
    'USD'    : 220,  # Regular volatility, well-traded
    'EUR'    : 220,  # Regular volatility, well-traded
    'GBP'    : 220,  # Regular volatility, well-traded
    'AUD'    : 110,  # Regular volatility, less well-traded
    'CAD'    : 110,  # Regular volatility, less well-traded
    'CHF'    : 110,  # Regular volatility, less well-traded
    'CNY'    : 110,  # Regular volatility, less well-traded
    'DKK'    : 110,  # Regular volatility, less well-traded
    'HKD'    : 110,  # Regular volatility, less well-traded
    'KRW'    : 110,  # Regular volatility, less well-traded
    'NOK'    : 110,  # Regular volatility, less well-traded
    'NZD'    : 110,  # Regular volatility, less well-traded
    'SEK'    : 110,  # Regular volatility, less well-traded
    'SGD'    : 110,  # Regular volatility, less well-traded
    'TWD'    : 110,  # Regular volatility, less well-traded
    'JPY'    : 370,  # Low volatility
}

# p.27, 76: Delta Concentration Thresholds for Credit Spread Risk Group
credit_delta_CT = {
    "Qualifying" : {
        1 : 1,    # Sovereigns including central banks
        2 : 0.19, # Corporate entities
        3 : 0.19, # Corporate entities
        4 : 0.19, # Corporate entities
        5 : 0.19, # Corporate entities
        6 : 0.19, # Corporate entities
        7 : 1,    # Sovereigns including central banks
        8 : 0.19, # Corporate entities
        9 : 0.19, # Corporate entities
        10: 0.19, # Corporate entities
        11: 0.19, # Corporate entities
        12: 0.19, # Corporate entities
        0 : 0.19, # Residual
    },
    "Non-Qualifying" : {
        1 : 0.19, # Investment Grades(RMBS & CMBS)
        2 : 0.19, # High Yield/Non-rated (RMBS & CMBS)
        0 : 0.19, # Residual
    }
}

# p.27, 77: Delta Concentration Thresholds for Equity Risk
equity_delta_CT = {
    1 : 4,     # Emerging Markets  - Large Cap
    2 : 4,     # Emerging Markets  - Large Cap
    3 : 4,     # Emerging Markets  - Large Cap
    4 : 4,     # Emerging Markets  - Large Cap
    5 : 20,    # Developed Markets - Large Cap
    6 : 20,    # Developed Markets - Large Cap
    7 : 20,    # Developed Markets - Large Cap
    8 : 20,    # Developed Markets - Large Cap
    9 : 0.98,  # Emerging Markets  - Small Cap
    10: 0.4,   # Developed Markets - Small Cap
    11: 650,   # Indexes, Funds, ETFs, Volatility Indexes
    12: 650,   # Indexes, Funds, ETFs, Volatility Indexes
    0 : 0.4,   # Residual - Not classified
}

# p.28, 78: Delta Concentration Thresholds for Commodity Risk
commodity_delta_CT = {
    1 : 310,  # Coal
    2 : 2500, # Crude Oil
    3 : 1700, # Oil Fractions
    4 : 1700, # Oil Fractions
    5 : 1700, # Oil Fractions
    6 : 2300, # Natural Gas
    7 : 2300, # Natural Gas
    8 : 1600, # Power
    9 : 1600, # Power
    10: 52,   # Freight, Dry or Wet
    11: 570,  # Base metals
    12: 1600, # Precious Metals
    13: 100,  # Agricultural
    14: 100,  # Agricultural
    15: 100,  # Agricultural
    16: 52,   # Other
    17: 4000, # Indices
}

# p.28, 80: Currency Categories
fx_category1 = ['USD', 'EUR', 'JPY', 'GBP', 'AUD', 'CHF', 'CAD'] # Significantly material
fx_category2 = ['BRL', 'CNY', 'HKD', 'INR', 'KRW', 'MXN', 'NOK', 'NZD', 'RUB', 'SEK', 'SGD', 'TRY', 'ZAR'] # Frequently traded

# p.28, 79: Delta Concentration Thresholds for FX Risk
fx_delta_CT = {
    'Category1' : 2100, # Significantly material
    'Category2' : 710,  # Frequently traded
    'Others'    : 120,  # All other currencies
}

# p.28, 81: Vega Concentration Thresholds for IR Risk
ir_vega_CT = {
    'Others' : 170,  # All other currencies
    'USD'    : 3800, # Regular volatility, well-traded
    'EUR'    : 3800, # Regular volatility, well-traded
    'GBP'    : 3800, # Regular volatility, well-traded
    'AUD'    : 540,  # Regular volatility, less well-traded
    'CAD'    : 540,  # Regular volatility, less well-traded
    'CHF'    : 540,  # Regular volatility, less well-traded
    'CNY'    : 540,  # Regular volatility, less well-traded
    'DKK'    : 540,  # Regular volatility, less well-traded
    'HKD'    : 540,  # Regular volatility, less well-traded
    'KRW'    : 540,  # Regular volatility, less well-traded
    'NOK'    : 540,  # Regular volatility, less well-traded
    'NZD'    : 540,  # Regular volatility, less well-traded
    'SEK'    : 540,  # Regular volatility, less well-traded
    'SGD'    : 540,  # Regular volatility, less well-traded
    'TWD'    : 540,  # Regular volatility, less well-traded
    'JPY'    : 1100, # Low volatility
}

# p.28, 83: Vega Concentration Thresholds for Credit Spread Risk
credit_vega_CT = {
    "Qualifying"     : 300,
    "Non-Qualifying" : 2.1,
}

# p.29, 84: Vega Concentration Thresholds for Equity Risk
equity_vega_CT = {
    1 : 370,  # Emerging Markets  - Large Cap
    2 : 370,  # Emerging Markets  - Large Cap
    3 : 370,  # Emerging Markets  - Large Cap
    4 : 370,  # Emerging Markets  - Large Cap
    5 : 1100, # Developed Markets - Large Cap
    6 : 1100, # Developed Markets - Large Cap
    7 : 1100, # Developed Markets - Large Cap
    8 : 1100, # Developed Markets - Large Cap
    9 : 100,  # Emerging Markets  - Small Cap
    10: 260,  # Developed Markets - Small Cap
    11: 3800, # Indexes, Funds, ETFs, Volatility Indexes
    12: 3800, # Indexes, Funds, ETFs, Volatility Indexes
    0 : 100,  # Residual - Not classified
}

# p.29, 85: Vega Concentration Thresholds for Commodity Risk
commodity_vega_CT = {
    1 : 200,  # Coal
    2 : 2200, # Crude Oil
    3 : 230,  # Oil Fractions
    4 : 230,  # Oil Fractions
    5 : 230,  # Oil Fractions
    6 : 3300, # Natural Gas
    7 : 3300, # Natural Gas
    8 : 730,  # Power
    9 : 730,  # Power
    10: 89,   # Freight, Dry or Wet
    11: 450,  # Base metals
    12: 770,  # Precious Metals
    13: 630,  # Agricultural
    14: 630,  # Agricultural
    15: 630,  # Agricultural
    16: 56,   # Other
    17: 56,   # Indices
}

# p.29, 86: Vega Concentration Thresholds for FX Risk
fx_vega_CT = {
    'Category1-Category1' : 2900,
    'Category1-Category2' : 1500,
    'Category1-Category3' : 840,
    'Category2-Category2' : 760,
    'Category2-Category3' : 490,
    'Category3-Category3' : 310,
}

# p.30, 88: Correlation between Risk Classes within Product Classes
corr_params = list(
    zip(
        [1.00, 0.05, 0.06, 0.06, 0.42, 0.16],
        [0.05, 1.00, 0.61, 0.61, 0.23, 0.27],
        [0.06, 0.61, 1.00, 0.44, 0.18, 0.16],
        [0.06, 0.61, 0.44, 1.00, 0.29, 0.27],
        [0.42, 0.23, 0.18, 0.29, 1.00, 0.26],
        [0.16, 0.27, 0.16, 0.27, 0.26, 1.00],
    )
)
