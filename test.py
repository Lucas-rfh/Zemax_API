# build_metalens.py
import os

# Import your custom tools!
from zemax_tools import PythonStandaloneApplication, generate_metalens_phase_grid

if __name__ == '__main__':
    # 1. Generate the phase grid
    print("Generating Phase Grid...")
    dat_filepath = generate_metalens_phase_grid(wavelength=0.000852, N=2048, focal_length=8.5)
    
    # 2. Connect to Zemax
    print("Connecting to OpticStudio...")
    zos = PythonStandaloneApplication()
    TheSystem = zos.TheSystem
    TheLDE = TheSystem.LDE

    # 3. Build the lens
    TheLDE.InsertNewSurfaceAt(1)
    Surface_1 = TheLDE.GetSurfaceAt(1)
    Surface_1.Thickness = 5.0     
    Surface_1.Material = "N-BK7"  
    
    # Apply Grid Phase
    grid_phase_settings = Surface_1.GetSurfaceTypeSettings(zos.ZOSAPI.Editors.LDE.SurfaceType.GridPhase)
    Surface_1.ChangeType(grid_phase_settings)
    Surface_1.ImportData.ImportDataFile(dat_filepath)

    # 4. Save
    save_path = os.path.join(os.path.dirname(__file__), "MyMetalens.zmx")
    TheSystem.SaveAs(save_path)
    print(f"Success! Saved to {save_path}")

    # 5. Clean up
    del zos