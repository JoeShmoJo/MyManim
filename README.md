# MyManim

## May 15 reservoir storage duration curve

The [55-second animation](may15_duration_curve.mp4) uses the daily reservoir record in `StorageTimeseries.csv` (September 1935–September 2019). It marks all 84 May 15 observations, moves them into a spreadsheet, and sorts the rows from highest to lowest storage. Each rank is converted to percent exceedance with the Weibull plotting position, `P = 100 * rank / (n + 1)`.

The remaining columns tip into two rows, with all 84 pairs labeled. The percent row settles into the horizontal axis, with major ticks every 10% and minor ticks every 5%. The storage cells then drop to their plotted heights, shrinking into points.

### Render on Windows

Install Python and put FFmpeg on your PATH. In PowerShell from this repository:

```powershell
py -m pip install numpy matplotlib
ffmpeg -version
py .\duration_curve.py --csv .\StorageTimeseries.csv --min-con-kaf 155.4 --output .\my_duration_curve.mp4
```

To use your own data, supply a CSV with headers `date,storage`, ISO dates such as `1935-05-15`, and one numeric storage value per date:

```powershell
py .\duration_curve.py --csv .\reservoir.csv --units 'acre-ft' --output .\my_duration_curve.mp4
```

The script includes available May 15 observations in 1935–2019 and requires at least two. The units option labels the plotted values. Use the same units in your CSV.

The included CSV uses end-of-day timestamps such as `15 May 1936, 24:00`. The script uses the reporting date printed in the file. Omit `--csv` to render the synthetic example.

The included render treats the CSV storage values as acre-feet. It divides them by 1,000 and subtracts the 155.4 kaf minimum conservation storage, including values below that baseline. The final two rows show storage above that minimum and the corresponding percent exceedance for each observation.
