# MyManim

## May 15 reservoir storage duration curve

The [48-second animation](may15_duration_curve.mp4) uses synthetic daily reservoir storage from 1935 through 2019. It selects each year's May 15 observation, sorts storage from highest to lowest, and converts rank to percent exceedance using the Weibull plotting position: `P = 100 * rank / (n + 1)`. With 85 observations, rank 43 lands at 50%. The animation moves selected observations from the daily plot into a date-and-storage table, collapses the table to May 15 rows, then sorts and ranks the storage values. The rank and date columns fade after exceedance is calculated. The remaining columns tip over, and each storage value moves to its height above the corresponding exceedance before the full curve appears.

### Render on Windows

Install Python and put FFmpeg on your PATH. In PowerShell from this repository:

```powershell
py -m pip install numpy matplotlib
ffmpeg -version
py .\duration_curve.py --output .\my_duration_curve.mp4
```

To use your own data, supply a CSV with headers `date,storage`, ISO dates such as `1935-05-15`, and one numeric storage value per date:

```powershell
py .\duration_curve.py --csv .\reservoir.csv --units 'acre-ft' --output .\my_duration_curve.mp4
```

The script includes available May 15 observations in 1935–2019 and requires at least two. The units option labels the plotted values. Use the same units in your CSV.
