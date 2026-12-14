import clr, os, winreg
import numpy as np
import matplotlib.pyplot as plt
from itertools import islice
import pandas as pd

class PythonStandaloneApplication(object):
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
            raise PythonStandaloneApplication.InitializationException("Unable to locate Zemax OpticStudio.  Try using a hard-coded path.")

        # add ZOS-API referencecs
        clr.AddReference(os.path.join(os.sep, dir, "ZOSAPI.dll"))
        clr.AddReference(os.path.join(os.sep, dir, "ZOSAPI_Interfaces.dll"))
        import ZOSAPI

        # create a reference to the API namespace
        self.ZOSAPI = ZOSAPI

        # create a reference to the API namespace
        self.ZOSAPI = ZOSAPI

        # Create the initial connection class
        self.TheConnection = ZOSAPI.ZOSAPI_Connection()

        if self.TheConnection is None:
            raise PythonStandaloneApplication.ConnectionException("Unable to initialize .NET connection to ZOSAPI")

        self.TheApplication = self.TheConnection.CreateNewApplication()
        if self.TheApplication is None:
            raise PythonStandaloneApplication.InitializationException("Unable to acquire ZOSAPI application")

        if self.TheApplication.IsValidLicenseForAPI == False:
            raise PythonStandaloneApplication.LicenseException("License is not valid for ZOSAPI use")

        self.TheSystem = self.TheApplication.PrimarySystem
        if self.TheSystem is None:
            raise PythonStandaloneApplication.SystemNotPresentException("Unable to acquire Primary system")

    def __del__(self):
        if self.TheApplication is not None:
            self.TheApplication.CloseApplication()
            self.TheApplication = None
        
        self.TheConnection = None
    
    def OpenFile(self, filepath, saveIfNeeded):
        if self.TheSystem is None:
            raise PythonStandaloneApplication.SystemNotPresentException("Unable to acquire Primary system")
        self.TheSystem.LoadFile(filepath, saveIfNeeded)

    def CloseFile(self, save):
        if self.TheSystem is None:
            raise PythonStandaloneApplication.SystemNotPresentException("Unable to acquire Primary system")
        self.TheSystem.Close(save)

    def SamplesDir(self):
        if self.TheApplication is None:
            raise PythonStandaloneApplication.InitializationException("Unable to acquire ZOSAPI application")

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
        var_lst = [y] * x;
        it = iter(data)
        res = [list(islice(it, i)) for i in var_lst]
        if transpose:
            return self.transpose(res);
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

#---------------------------------------------------------------------------
# LIST OF FUNCTIONS
#---------------------------------------------------------------------------

def generate_metalens_phase_grid(wavelength, N, focal_length, NA=0.5):
    """
    Generates a Hyperbolic Metalens Phase Grid and saves it as a Zemax .DAT file.
    """
    # Calculate the Semi-Diameter based on NA and f[cite: 2]
    semi_diameter = focal_length * np.tan(np.arcsin(NA))
    
    # Point spacing (dx)[cite: 2]
    dx = 2 * semi_diameter / (N - 1)

    # Generate Data Matrix using fast NumPy vectorization
    xvals = np.linspace(-semi_diameter, semi_diameter, N)
    yvals = np.linspace(-semi_diameter, semi_diameter, N)
    X, Y = np.meshgrid(xvals, yvals)

    # Calculate radial distance squared (r^2 = x^2 + y^2)[cite: 2]
    r_sq = X**2 + Y**2

    # Hyperbolic phase profile[cite: 2]
    # Formula: 2 * pi * (f - sqrt(r^2 + f^2)) / lambda[cite: 2]
    phase_matrix = 2 * np.pi * (focal_length - np.sqrt(r_sq + focal_length**2)) / wavelength

    # Flatten the matrix into a 1D array to write to the DAT file line-by-line[cite: 2]
    surf_dat_clean = phase_matrix.flatten()

    # Build the path to the {Zemax}\Objects\Grid Files folder using the Windows Registry[cite: 2]
    try:
        aKey = winreg.OpenKey(winreg.ConnectRegistry(None, winreg.HKEY_CURRENT_USER), r"Software\Zemax", 0, winreg.KEY_READ)
        zemax_data = winreg.QueryValueEx(aKey, 'ZemaxRoot')[0]
        winreg.CloseKey(aKey)
    except WindowsError:
        raise Exception("Could not find Zemax root directory in the Windows Registry.")

    grid_dir = os.path.join(zemax_data, 'Objects', 'Grid Files')
    
    # Define the output filename 
    f_str = str(focal_length).replace('.', 'p')
    filename = os.path.join(grid_dir, f'hyperbolic_metalens_python{N}_{f_str}mm.dat')

    # Open the file and write the data
    with open(filename, 'w') as fileID:
        # Print the required header line: npix npix dx dy 0 0 0[cite: 2]
        fileID.write(f"{N} {N} {dx:.10g} {dx:.10g} 0 0 0\n")
        
        # Iterate through the flattened array and print each value followed by four zeroes[cite: 2]
        for val in surf_dat_clean:
            fileID.write(f"{val:.20g} 0 0 0 0\n")

    print(f"Generated Phase Grid DAT file: {filename}")
    return filename


def planoconv(TheLDE, ref, csv_path, pos1, pos2):
    df = pd.read_csv(csv_path)
    mask = df.iloc[:, 0] == ref
    
    # Check if the string exists in the dataframe to avoid errors
    if not mask.any():
        print(f"Lens '{ref}' not found.")
        return None
        
    # 2. Get the index of the first matching row
    row_index = df[mask].index[0]
    
    # 3. Extract the 4th (index 3) and 5th (index 4) columns for that row
    # We use .loc to find the row by its index label, and .iloc to select columns by position
    extracted_variable = df.loc[row_index].iloc[[4, 5]].tolist()

    # Setup Surface (The Convex Surface)
    TheLDE.InsertNewSurfaceAt(pos1)
    TheLDE.InsertNewSurfaceAt(pos2)

    surf1 = TheLDE.GetSurfaceAt(pos1)
    surf1.Comment = ref
    surf1.Radius = extracted_variable[0]
    surf1.Thickness = extracted_variable[0]
    surf1.Material = "N-BK7"

    surf2 = TheLDE.GetSurfaceAt(3)
    surf2.Comment = "Lens Back (Plano)"
    surf2.Radius = 0.0         # inf
    surf2.Thickness = 20.0

def glass_plate(thickness, n):
    