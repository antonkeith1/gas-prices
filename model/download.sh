# Downloads the public files that prepare_data.py reads:  sh download.sh <folder>
# pr_all.csv and pr_ex_mg.xlsx come from https://www.eia.gov/state/seds/ by hand (once a year, late June)
cd "$1" || exit 1
get() { curl --silent --show-error --fail --max-time 90 --remote-name "$1" || echo "not downloaded: $1"; }
for fuel in EPMR EPMM EPMP EPM0; do get "https://www.eia.gov/dnav/pet/xls/PET_PRI_GND_A_${fuel}_PTE_DPGAL_W.xls"; done
for key in WGTSTUS1w WPULEUS3w; do get "https://www.eia.gov/dnav/pet/hist_xls/$key.xls"; done
get https://www.eia.gov/petroleum/marketing/monthly/xls/fueltaxes.xlsx
# diesel: weekly prices, state prices before tax (they end in 2011), gallons sold and the old tax tables
for file in PRI_GND_A_EPD2D_PTE_DPGAL_W PRI_DIST_A_EPD2D_PTC_DPGAL_M CONS_821USE_A_EPD2D_VHN_MGAL_A; do get "https://www.eia.gov/dnav/pet/xls/PET_$file.xls"; done
for year in 2004 2005 2006 2007 2008 2009 2010; do
  curl --silent --show-error --fail --max-time 90 --output "enote-$year.pdf" "https://www.eia.gov/petroleum/marketing/monthly/archive/$year/${year}_12/pdf/enote.pdf" || echo "not downloaded: enote-$year.pdf"
done
# BLS answers 25 requests a day for each internet address, with 25 series and 10 years in each
year=$(date +%Y)
for fuel in 74714 74715 74716; do
  ids=$(for m in S11A S12A S12B S23A S23B S24A S24B S35A S35B S35C S35D S35E S37A S37B S48A S48B S49A S49B S49C S49D S49E S49F S49G; do printf '"APU%s%s",' $m $fuel; done)
  curl --silent --show-error --max-time 90 --header 'Content-Type: application/json' --data "{\"seriesid\":[${ids%,}],\"startyear\":\"$((year - 8))\",\"endyear\":\"$year\"}" --output "bls-$fuel-$((year - 8)).json" https://api.bls.gov/publicAPI/v1/timeseries/data/
done
