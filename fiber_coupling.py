import clr, os, winreg
from itertools import islice
import numpy as np
# This boilerplate requires the 'pythonnet' module.
# The following instructions are for installing the 'pythonnet' module via pip:
#    1. Ensure you are running a Python version compatible with PythonNET. Check the article "ZOS-API using Python.NET" or
#    "Getting started with Python" in our knowledge base for more details.
#    2. Install 'pythonnet' from pip via a command prompt (type 'cmd' from the start menu or press Windows + R and type 'cmd' then enter)
#
#        python -m pip install pythonnet

def compute_and_analyze_coupling(system, thorlabs_part_no):
    # -------------------------------------------------------------
    # 1. Physical Parameter Calculations
    # -------------------------------------------------------------
    wavelength_nm = 1550.0
    wavelength_mm = wavelength_nm * 1e-6    # 0.00155 mm
    focal_length_mm = 100.0
    fiber_diameter_um = 7.0
    fiber_diameter_mm = fiber_diameter_um * 1e-3  # 0.007 mm
    fiber_waist_w0_mm = fiber_diameter_mm / 2.0  # 0.0035 mm

    # Optimal 1/e^2 beam diameter to match fiber mode waist
    input_beam_diameter = (4.0 * wavelength_mm * focal_length_mm) / (np.pi * fiber_diameter_mm)
    print(f"Calculated Input Beam Diameter (EPD): {input_beam_diameter:.3f} mm")

    # -------------------------------------------------------------
    # 2. Connect to OpticStudio
    # -------------------------------------------------------------
    # connection = ZOSAPI.ZOSAPI_Connection()
    # app = connection.CreateNewApplication()
    # system = app.TheSystem

    # # Create new sequential system
    # system.New(False)

    # -------------------------------------------------------------
    # 3. Load Thorlabs Lens from Catalog
    # -------------------------------------------------------------
    catalog_tool = system.Tools.OpenLensCatalogs()
    catalog_tool.SelectedVendor = "THORLABS"
    
    # Run the tool to populate the results for the selected vendor
    catalog_tool.RunAndWaitForCompletion()

    # LensesForVendor returns an integer representing the total count of lenses
    lens_count = catalog_tool.LensesForVendor
    lens_found = False

# Iterate through the results to find our part number
    for i in range(lens_count):
        # Extract the specific ILensCatalogLens object
        lens_item = catalog_tool.GetResult(i)
        
        # Check if the name matches the requested part number
        if lens_item is not None and lens_item.LensName.upper() == thorlabs_part_no.upper():
            # Load lens and do NOT save the previous system
            lens_item.LoadLens(False)
            
            lens_found = True
            print(f"Successfully loaded {thorlabs_part_no} from Thorlabs catalog.")
            break

    catalog_tool.Close()

    if not lens_found:
        print(f"Error: Part number '{thorlabs_part_no}' not found in Thorlabs catalog.")
        return

    # -------------------------------------------------------------
    # 4. Configure System Explorer (Wavelength & Entrance Pupil)
    # -------------------------------------------------------------
    # Set Wavelength = 1550 nm
    waves = system.SystemData.Wavelengths
    wave1 = waves.GetWavelength(1)
    wave1.Wavelength = wavelength_nm

    # Set System Aperture = Entrance Pupil Diameter (Calculated Beam Diameter)
    sys_aperture = system.SystemData.Aperture
    sys_aperture.ApertureType = ZOSAPI.SystemData.ZemaxApertureType.EntrancePupilDiameter
    sys_aperture.ApertureValue = input_beam_diameter

    # Quick Focus to bring surface to paraxial focal plane
    quick_focus = system.Tools.OpenQuickFocus()
    quick_focus.RunAndWaitForCompletion()
    quick_focus.Close()

    # -------------------------------------------------------------
    # 5. Fiber Coupling Analysis
    # -------------------------------------------------------------
    analysis = system.Analyses.New_Analysis(ZOSAPI.Analysis.AnalysisIDM.FiberCoupling)
    settings = analysis.GetSettings()
    
    # Cast settings to ISingleModeCoupling Settings
    sm_settings = ZOSAPI.Analysis.Settings.Coupling.ISingleModeCouplingSettings(settings)
    
    # Define fiber parameters (Receiver Fiber Waist W0 in µm)
    sm_settings.WaistX = fiber_waist_w0_mm * 1000.0  # 3.5 µm
    sm_settings.WaistY = fiber_waist_w0_mm * 1000.0  # 3.5 µm
    
    # Run analysis
    analysis.ApplyAndWaitForCompletion()
    results = analysis.GetResults()

    # Extract text results containing efficiency data
    text_filename = os.path.join(os.getcwd(), "coupling_results.txt")
    results.GetTextFile(text_filename)

    print("\n--- Coupling Efficiency Analysis Results ---")
    with open(text_filename, 'r') as f:
        for line in f:
            if "Efficiency" in line or "Coupling" in line or "Receiver" in line:
                print(line.strip())


class PythonStandaloneApplication1(object):
    class LicenseException(Exception):
        pass
    class ConnectionException(Exception):
        pass
    class InitializationException(Exception):
        pass
    class SystemNotPresentException(Exception):
        pass

    def __init__(self, path=None):
        # determine location of ZOSAPI_NetHelper.dll & add as reference
        aKey = winreg.OpenKey(winreg.ConnectRegistry(None, winreg.HKEY_CURRENT_USER), r"Software\Zemax", 0, winreg.KEY_READ)
        zemaxData = winreg.QueryValueEx(aKey, 'ZemaxRoot')
        NetHelper = os.path.join(os.sep, zemaxData[0], r'ZOS-API\Libraries\ZOSAPI_NetHelper.dll')
        winreg.CloseKey(aKey)
        clr.AddReference(NetHelper)
        import ZOSAPI_NetHelper
        
        # Find the installed version of OpticStudio
        #if len(path) == 0:
        if path is None:
            isInitialized = ZOSAPI_NetHelper.ZOSAPI_Initializer.Initialize()
        else:
            # Note -- uncomment the following line to use a custom initialization path
            isInitialized = ZOSAPI_NetHelper.ZOSAPI_Initializer.Initialize(path)
        
        # determine the ZOS root directory
        if isInitialized:
            dir = ZOSAPI_NetHelper.ZOSAPI_Initializer.GetZemaxDirectory()
        else:
            raise PythonStandaloneApplication1.InitializationException("Unable to locate Zemax OpticStudio.  Try using a hard-coded path.")

        # add ZOS-API referencecs
        clr.AddReference(os.path.join(os.sep, dir, "ZOSAPI.dll"))
        clr.AddReference(os.path.join(os.sep, dir, "ZOSAPI_Interfaces.dll"))
        import ZOSAPI

        # create a reference to the API namespace
        self.ZOSAPI = ZOSAPI

        # Create the initial connection class
        self.TheConnection = ZOSAPI.ZOSAPI_Connection()

        if self.TheConnection is None:
            raise PythonStandaloneApplication1.ConnectionException("Unable to initialize .NET connection to ZOSAPI")

        self.TheApplication = self.TheConnection.CreateNewApplication()
        if self.TheApplication is None:
            raise PythonStandaloneApplication1.InitializationException("Unable to acquire ZOSAPI application")

        if self.TheApplication.IsValidLicenseForAPI == False:
            raise PythonStandaloneApplication1.LicenseException("License is not valid for ZOSAPI use")

        self.TheSystem = self.TheApplication.PrimarySystem
        if self.TheSystem is None:
            raise PythonStandaloneApplication1.SystemNotPresentException("Unable to acquire Primary system")

    def __del__(self):
        try:
            if self.TheApplication is not None:
                self.TheApplication.CloseApplication()
        except TypeError:
            # Suppress pythonnet garbage collection teardown errors
            pass
        finally:
            self.TheApplication = None
            self.TheConnection = None
    
    def OpenFile(self, filepath, saveIfNeeded):
        if self.TheSystem is None:
            raise PythonStandaloneApplication1.SystemNotPresentException("Unable to acquire Primary system")
        self.TheSystem.LoadFile(filepath, saveIfNeeded)

    def CloseFile(self, save):
        if self.TheSystem is None:
            raise PythonStandaloneApplication1.SystemNotPresentException("Unable to acquire Primary system")
        self.TheSystem.Close(save)

    def SamplesDir(self):
        if self.TheApplication is None:
            raise PythonStandaloneApplication1.InitializationException("Unable to acquire ZOSAPI application")

        return self.TheApplication.SamplesDir

    def ExampleConstants(self):
        if self.TheApplication.LicenseStatus == self.ZOSAPI.LicenseStatusType.PremiumEdition:
            return "Premium"
        elif self.TheApplication.LicenseStatus == self.ZOSAPI.LicenseStatusType.EnterpriseEdition:
            return "Enterprise"
        elif self.TheApplication.LicenseStatus == self.ZOSAPI.LicenseStatusType.ProfessionalEdition:
            return "Professional"
        elif self.TheApplication.LicenseStatus == self.ZOSAPI.LicenseStatusType.StandardEdition:
            return "Standard"
        elif self.TheApplication.LicenseStatus == self.ZOSAPI.LicenseStatusType.OpticStudioHPCEdition:
            return "HPC"
        else:
            return "Invalid"
    
    def reshape(self, data, x, y, transpose = False):
        """Converts a System.Double[,] to a 2D list for plotting or post processing
        
        Parameters
        ----------
        data      : System.Double[,] data directly from ZOS-API 
        x         : x width of new 2D list [use var.GetLength(0) for dimension]
        y         : y width of new 2D list [use var.GetLength(1) for dimension]
        transpose : transposes data; needed for some multi-dimensional line series data
        
        Returns
        -------
        res       : 2D list; can be directly used with Matplotlib or converted to
                    a numpy array using numpy.asarray(res)
        """
        if type(data) is not list:
            data = list(data)
        var_lst = [y] * x
        it = iter(data)
        res = [list(islice(it, i)) for i in var_lst]
        if transpose:
            return self.transpose(res)
        return res
    
    def transpose(self, data):
        """Transposes a 2D list (Python3.x or greater).  
        
        Useful for converting mutli-dimensional line series (i.e. FFT PSF)
        
        Parameters
        ----------
        data      : Python native list (if using System.Data[,] object reshape first)    
        
        Returns
        -------
        res       : transposed 2D list
        """
        if type(data) is not list:
            data = list(data)
        return list(map(list, zip(*data)))

if __name__ == '__main__':
    zos = PythonStandaloneApplication1()
    
    # load local variables
    ZOSAPI = zos.ZOSAPI
    TheApplication = zos.TheApplication
    TheSystem = zos.TheSystem
    
    # Insert Code Here
    thorlabs_ref = "AC254-100-C-ML" 
    compute_and_analyze_coupling(system=TheSystem, thorlabs_part_no=thorlabs_ref)
    
    # This will clean up the connection to OpticStudio.
    # Note that it closes down the server instance of OpticStudio, so for maximum performance do not do
    # this until you need to.
    del zos
    zos = None