import xml.etree.ElementTree as ET
import pandas as pd 
import os
from tkinter import Tk
from tkinter.filedialog import askdirectory
from multiprocessing import Pool, cpu_count
from tqdm import tqdm

"""
Speed optimisation possible - only magnetic pole connectors require sorting. 
All connectors sorted. 
Run time could be reduced to 1 minute with tweaking
"""

MAX_RETRIES = 5

def set_permissions(args):
    xml_file_path, folder_path = args
    try:
        tree = ET.parse(xml_file_path)
        root = tree.getroot()

        filenames = []
        for connector in root.findall('.//Connector'):
            for attr_value in connector.attrib.values():
                filenames.append(attr_value)

        for j in filenames:
            data_file_path = os.path.join(folder_path, j)

            if not os.path.exists(data_file_path):
                return (False, f"Referenced file not found: {data_file_path}")

            os.chmod(data_file_path, 0o666)
        return (True, xml_file_path)  
    except Exception as e:
        return (False, f"{xml_file_path}: {e}")

def process_point_export(args):
    xml_file_path, folder_path = args
    try:
        tree = ET.parse(xml_file_path)
        root = tree.getroot()

        filenames = []
        for connector in root.findall('.//Connector'):
            for attr_value in connector.attrib.values():
                filenames.append(attr_value)

        for j in filenames:
            data_file_path = os.path.join(folder_path, j)

            if not os.path.exists(data_file_path):
                return (False, f"Referenced file not found: {data_file_path}")

            with open(data_file_path, 'r') as f:
                header_line = f.readline().strip()

            df = pd.read_csv(data_file_path, sep=r'\s+', skiprows=1)
            df_sorted = df.sort_values(by=df.columns[0])

            with open(data_file_path, 'w') as f_out:
                f_out.write(header_line + '\n')
                df_sorted.to_csv(f_out, sep='\t', index=False)

        return (True, xml_file_path)
    except Exception as e:
        return (False, f"{xml_file_path}: {e}")

def retry_process(func, args_list):
    failures = []
    attempts = 0
    to_retry = args_list

    while to_retry and attempts < MAX_RETRIES:
        attempts += 1
        print(f"\nAttempt {attempts} for {func.__name__}...")
        current_failures = []

        with Pool(processes=cpu_count()) as pool:
            for success, message in tqdm(pool.imap_unordered(func, to_retry),
                                         total=len(to_retry), desc=f"{func.__name__} attempt {attempts}", ncols=80):
                if not success:
                    current_failures.append(message)
        next_retry = []
        for fail_msg in current_failures:
            if isinstance(fail_msg, str):
                file_path = fail_msg.split(":")[0]
                next_retry.append((file_path, to_retry[0][1])) 
            else:
                next_retry.append(fail_msg)

        to_retry = next_retry
        failures.extend(current_failures)

    return failures

def main():
    Tk().withdraw()
    folder_path = askdirectory(title='Select Folder')
    print (folder_path)
    if not folder_path:
        print("No folder selected.")
        return

    matching_file_paths = [
        os.path.join(folder_path, f)
        for f in os.listdir(folder_path)
        if f.endswith('_Point_Export.xml') and os.path.isfile(os.path.join(folder_path, f))
    ]

    if not matching_file_paths:
        print("No files ending with '_Point_Export.xml' were found in the selected folder.")
        return

    args_list = [(path, folder_path) for path in matching_file_paths]

    print("\n🔒 Setting file permissions with retries...")
    failures_permissions = retry_process(set_permissions, args_list)
    
    failed_permission_paths = set()
    for msg in failures_permissions:
        path = msg.split(":")[0] if isinstance(msg, str) else msg[1]
        failed_permission_paths.add(path)

    successful_permission_args = [args for args in args_list if args[0] not in failed_permission_paths]

    print("\n⚙️ Processing point exports with retries...")
    failures_processing = retry_process(process_point_export, successful_permission_args)

    print("\n✅ All tasks finished.")
    if failures_permissions or failures_processing:
        print("\n❌ The following issues occurred:")
        for fail_msg in failures_permissions + failures_processing:
            print("   -", fail_msg)
    else:
        print("\n🎉 All files processed successfully without errors.")

if __name__ == "__main__":
    main()
