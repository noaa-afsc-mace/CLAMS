import math
import pyqtgraph as pg 

from PyQt6.QtCore import *
from PyQt6.QtWidgets import QDialog

from ui import ui_CPSSpecPlots

class SpecPlotsDialog(QDialog, ui_CPSSpecPlots.Ui_Dialog):
    '''Dialog class for CPSSpecPlots.ui'''
    def __init__(self, parent=None):
        super(SpecPlotsDialog, self).__init__(parent)
        self.setupUi(self)
        # Style the plots (optional, but looks nice!)
        self.LWPlot.setBackground('w') # white background
        self.LWPlot.setTitle("Length vs. Weight - Current Haul", color="b", size="12pt")
        self.LWPlot.setLabel('left', 'Weight (g)', color='black')
        self.LWPlot.setLabel('bottom', 'Length (mm)', color='black')
        self.LWPlot.showGrid(x=True, y=True)

        self.OtoLengthPlot.setBackground('w')
        self.OtoLengthPlot.setTitle("Otolith vs. Lengths Taken - Whole Survey", color="b", size="12pt")
        self.OtoLengthPlot.setLabel('left', 'Count', color='black')
        self.OtoLengthPlot.setLabel('bottom', 'Length (mm)', color='black')
        self.OtoLengthPlot.showGrid(x=True, y=True)
        
        # Call the method to draw the data
        self.plot_data()

    def showPlots(self):
        # Pass `self` so the dialog can access the database or variables from the main window!
        plots_dialog = SpecPlotsDialog(parent=self)
        plots_dialog.exec()

    def plot_data(self):
        '''Extracts data from the database and plots it on the graph widgets.'''
        
        # 1. Grab the active species info
        species_name = self.parent().activeSpcName.lower()
        species_code = str(self.parent().activeSpcCode)
        
        # 2. Determine the correct length column and bin sizes based on the species
        if "anchovy" in species_name or "sardine" in species_name or species_code in ['161828', '161729']:
            length_col = "standard_length_mm"
            x_label = "Standard Length (mm)"
            bin_step = 10
            bins = list(range(10, 330, bin_step)) # 10 to 320
        elif "mackerel" in species_name or species_code in ['172412', '168586', '164792', '161746', '551209','161702','162053','162028','162030','162035','162049','166012','162051',
                                                            '161983','161975','161976','161977','161979','161980','161989','161974'
                                                            ]:
            length_col = "fork_length_mm"
            x_label = "Fork Length (mm)"
            bin_step = 25
            bins = list(range(0, 625, bin_step)) # 0 to 600
        else:
            length_col = "length" 
            x_label = "Length (mm)"
            bin_step = 10
            bins = list(range(0, 1000, bin_step))

        # Update the X-axis labels
        self.LWPlot.setLabel('bottom', x_label, color='black')
        self.OtoLengthPlot.setLabel('bottom', x_label, color='black')

        # ==========================================
        # PLOT 1: LENGTH VS WEIGHT (Current Haul)
        # ==========================================
        sql_lw = (f"SELECT {length_col}, weight_g FROM {self.parent().schema}.v_specimen_measurements "
                  f"WHERE ship = {self.parent().ship} AND survey = {self.parent().survey} "
                  f"AND event_id = {self.parent().activeHaul} " # Only current haul
                  f"AND species_code = {self.parent().activeSpcCode} "
                  f"AND {length_col} IS NOT NULL AND weight_g IS NOT NULL")
        
        query_lw = self.parent().db.dbQuery(sql_lw)
        
        lengths = []
        weights = []
        for length, weight in query_lw:
            lengths.append(float(length))
            weights.append(float(weight))
            
        self.LWPlot.clear() 
        if lengths and weights:
            self.LWPlot.plot(lengths, weights, pen=None, symbol='o', symbolSize=8, symbolBrush='k')

# --- Theoretical Length-Weight Curve ---
            lw_params = {
                "sardine": {"intercept": -12.31667, "slope": 3.198896},
                "anchovy": {"intercept": -12.03663, "slope": 3.114000},
                "pacific mackerel": {"intercept": -13.01634, "slope": 3.299816},
                "jack mackerel": {"intercept": -11.42293, "slope": 3.010456},
                "pacific herring": {"intercept": -12.72208, "slope": 3.235567},
                "hake": {"intercept": -12.39755, "slope": 3.078660}
            }

            # Figure out if our active species is in the reference dictionary
            matched_key = None
            for key in lw_params:
                if key in species_name:
                    matched_key = key
                    break
            
            # If we have a match, draw the theoretical curve!
            if matched_key:
                intercept = lw_params[matched_key]["intercept"]
                slope = lw_params[matched_key]["slope"]
                
                # Create a smooth X array from the minimum to maximum lengths in our scatter plot
                min_l = max(1.0, min(lengths)) # Avoid log(0) just in case
                max_l = max(lengths)
                
                # Generate 100 points for a smooth curve
                step = (max_l - min_l) / 100.0
                if step > 0:
                    curve_x = [min_l + i * step for i in range(101)]
                    
                    # Apply the power-law equation: W = exp(intercept + slope * ln(L))
                    curve_y = [math.exp(intercept + slope * math.log(x)) for x in curve_x]
                    
                    # Plot the theoretical line (solid red line, thickness 2)
                    self.LWPlot.plot(curve_x, curve_y, pen=pg.mkPen(color='r', width=2))

        # ==========================================
        # PLOT 2: OTOLITH FREQUENCY (Entire Survey)
        # ==========================================
        # For northern anchovy, we want the plots to restart when we get to the northern stock (>40.44 latitude)
        # for all other species, the plots will be for the entire survey 
        stock_filter = None  # Will be 'central', 'northern', or None

        # 1. If Northern Anchovy (161828), check the current haul's LatitudeEQ
        if species_code == '161828':
            lat_sql = (f"SELECT parameter_value FROM {self.parent().schema}.event_data "
                       f"WHERE ship = {self.parent().ship} AND survey = {self.parent().survey} "
                       f"AND event_id = {self.parent().activeHaul} "
                       f"AND event_parameter = 'LatitudeEQ'")
            lat_query = self.parent().db.dbQuery(lat_sql)
            active_lat_row = lat_query.first()

            if active_lat_row and active_lat_row[0] is not None:
                try:
                    active_lat = float(active_lat_row[0])
                    if active_lat < 40.44:
                        stock_filter = 'central'
                        self.OtoLengthPlot.setTitle("Otolith vs. Lengths Taken - Central Stock", color="b", size="12pt")
                    else:
                        stock_filter = 'northern'
                        self.OtoLengthPlot.setTitle("Otolith vs. Lengths Taken - Northern Stock", color="b", size="12pt")
                except ValueError:
                    self.OtoLengthPlot.setTitle("Otolith vs. Lengths Taken - Whole Survey", color="b", size="12pt")
            else:
                self.OtoLengthPlot.setTitle("Otolith vs. Lengths Taken - Whole Survey (No Lat)", color="b", size="12pt")
        else:
            self.OtoLengthPlot.setTitle("Otolith vs. Lengths Taken - Whole Survey", color="b", size="12pt")

        # 2. Query survey-wide data (joining event_data if filtering anchovy by stock)
        if stock_filter is not None:
            sql_oto = (f"SELECT v.{length_col}, v.alpha_barcode, ed.parameter_value "
                       f"FROM {self.parent().schema}.v_specimen_measurements v "
                       f"JOIN {self.parent().schema}.event_data ed "
                       f"  ON v.ship = ed.ship AND v.survey = ed.survey AND v.event_id = ed.event_id "
                       f"WHERE v.ship = {self.parent().ship} AND v.survey = {self.parent().survey} "
                       f"AND v.species_code = {self.parent().activeSpcCode} "
                       f"AND v.{length_col} IS NOT NULL "
                       f"AND ed.event_parameter = 'LatitudeEQ'")
        else:
            sql_oto = (f"SELECT {length_col}, alpha_barcode FROM {self.parent().schema}.v_specimen_measurements "
                       f"WHERE ship = {self.parent().ship} AND survey = {self.parent().survey} "
                       f"AND species_code = {self.parent().activeSpcCode} "
                       f"AND {length_col} IS NOT NULL")

        query_oto = self.parent().db.dbQuery(sql_oto)

        # Initialize dictionaries to hold our counts for each bin
        len_only_counts = {b: 0 for b in bins}
        oto_counts = {b: 0 for b in bins}

        for row in query_oto:
            # 3. Skip fish from the other stock if stock_filter is active
            if stock_filter is not None:
                try:
                    haul_lat = float(row[2])
                except (ValueError, TypeError):
                    continue
                if stock_filter == 'central' and haul_lat >= 40.44:
                    continue
                elif stock_filter == 'northern' and haul_lat < 40.44:
                    continue

            length_val = float(row[0])
            barcode = row[1]

            # Replicate R's cut() function by flooring to the nearest bin step
            bin_val = int((length_val // bin_step) * bin_step)

            if bin_val in bins:
                if barcode:
                    # Has a barcode -> It's an Otolith
                    oto_counts[bin_val] += 1
                else:
                    # No barcode -> It's just a Length
                    len_only_counts[bin_val] += 1

        self.OtoLengthPlot.clear()

        # Add a legend if it doesn't already exist
        if self.OtoLengthPlot.plotItem.legend is None:
            legend = self.OtoLengthPlot.addLegend()
        else:
            legend = self.OtoLengthPlot.plotItem.legend
            legend.clear()

        # Anchor the top-right of the legend (1, 0) to the top-right of the plot (1, 0)
        legend.anchor((1, 0), (1, 0), offset=(-10, 10))

        # Extract data into lists for plotting
        x_vals = list(oto_counts.keys())
        oto_y = list(oto_counts.values())

        # To mimic a stacked bar chart, the background bar must be the TOTAL height
        total_y = [len_only_counts[x] + oto_counts[x] for x in x_vals]

        # Draw the total (Lengths + Otoliths) in the back
        bg_total = pg.BarGraphItem(x=x_vals, height=total_y, width=bin_step * 0.9, brush='black', name='Lengths')
        self.OtoLengthPlot.addItem(bg_total)

        # Draw the Otoliths in the front
        bg_oto = pg.BarGraphItem(x=x_vals, height=oto_y, width=bin_step * 0.9, brush='darkgray', name='Otoliths')
        self.OtoLengthPlot.addItem(bg_oto)

        # --- ADD THE HORIZONTAL LINE ---
        hline = pg.InfiniteLine(pos=50, angle=0, pen=pg.mkPen('r', width=2, style=Qt.PenStyle.DashLine))
        self.OtoLengthPlot.addItem(hline)