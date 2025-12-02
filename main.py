import tkinter as tk
import tkinter.messagebox
from tkinter import PhotoImage
import customtkinter as ctk
import re
import validators
import website_downloader.website_downloader as webd
import os
import os.path
import glob

import webbrowser

from tkinter import simpledialog
from tkinter import filedialog
from pathlib import Path

import configparser as confparser

ctk.set_appearance_mode("System")
ctk.set_default_color_theme("blue")

APP_NAME = "Offline Website Manager"

LOGO_PATH = os.path.join(
    os.getcwd(), "owm_icon.png"
)

# class Site:
#     def __init__(self, path):
#         self.path = path


class ConfigManager:
    def __init__(self):
        self.__parser = confparser.ConfigParser()

    # loads or initializes a config
    def load_or_init(self, path: str):
        if os.path.exists(path) == False:
            self.__parser["DEFAULT"] = {
                "save_dir": os.getcwd()
            }

            with open(path, 'w') as config_file:
                self.__parser.write(config_file)
        else:
            self.__parser.read(path)

    def write(self, path: str):
        with open(path, 'w') as config_file:
            self.__parser.write(config_file)

    @property
    def save_dir(self):
        return self.__parser["DEFAULT"]["save_dir"]

    @save_dir.setter
    def save_dir(self, value: str):
        self.__parser["DEFAULT"]["save_dir"] = value


class App(ctk.CTk):
    def __init__(self, save_dir):
        super().__init__()

        self.config_path = os.path.join(os.getcwd(), "config.ini")

        self.config = ConfigManager()
        self.config.load_or_init(self.config_path)

        self.website_list = []

        # configure window
        self.title(APP_NAME)
        self.geometry(f"{1500}x{800}")

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure((0, 1, 2, 3), weight=1)

        self.sidebar_frame = ctk.CTkFrame(self, width=140, corner_radius=0)
        self.sidebar_frame.grid(row=0, column=0, rowspan=4, sticky="nsew")
        self.sidebar_frame.grid_rowconfigure(4, weight=1) # push down

        self.logo = PhotoImage(file=LOGO_PATH)
        self.logo_canvas = tk.Canvas(self.sidebar_frame, width = self.logo.width(), height = self.logo.height())
        self.logo_canvas.grid(row=0, column=0)
        self.logo_canvas.create_image(0, 0, image=self.logo, anchor=tk.NW)

        self.logo_label = ctk.CTkLabel(self.sidebar_frame, text=APP_NAME, font=ctk.CTkFont(size=20, weight="bold"))
        self.logo_label.grid(row=1, column=0, padx=20, pady=20)

        self.save_dir_tbox = ctk.CTkTextbox(self.sidebar_frame, corner_radius=20, height=40, wrap="none")
        self.save_dir_tbox.grid(row=2, column=0, sticky="nsew", padx=20)
        self.save_dir_tbox.insert("0.0", self.config.save_dir)
        self.save_dir_tbox.configure(state="disabled")

        self.change_save_dir_btn = ctk.CTkButton(
            self.sidebar_frame,
            text="Change Save Directory", command=self.on_change_save_dir_btn
        )
        self.change_save_dir_btn.grid(row=3, column=0)


        self.scaling_optionemenu = ctk.CTkOptionMenu(
            self.sidebar_frame,
            values=["80%", "90%", "100%", "110%", "120%", "130%", "150%", "200%"],
            command=self.on_scaling_change
        )

        self.scaling_optionemenu.grid(row=8, column=0, padx=20, pady=(10, 20))
        self.scaling_label = ctk.CTkLabel(self.sidebar_frame, text="UI Scaling:")
        self.scaling_label.grid(row=7, column=0, padx=20, pady=(10, 0))

        # Tab view
        self.tabview = ctk.CTkTabview(self, width=240)
        self.tabview.grid(row=0, column=1, rowspan=4, padx=(20, 20), pady=(20, 20), sticky="nsew")

        MANAGE_TAB_ID = "manage"

        self.tabview.add(MANAGE_TAB_ID)

        self.tabview.tab(MANAGE_TAB_ID).grid_columnconfigure((0, 1), weight=0)
        self.tabview.tab(MANAGE_TAB_ID).grid_columnconfigure(2, weight=1)
        self.tabview.tab(MANAGE_TAB_ID).grid_rowconfigure(0, weight=1)

        self.website_list = ctk.CTkScrollableFrame(
            self.tabview.tab(MANAGE_TAB_ID),
            label_text = "website list"
        )

        self.website_list.grid(row=0, column=0, columnspan=3, padx=(20, 0), pady=(20, 0), sticky="nsew")

        self.update_website_list()
            

        self.save_website_btn = ctk.CTkButton(
            self.tabview.tab(MANAGE_TAB_ID),
            text="Save Website", command=self.on_save_website
        )
        self.save_website_btn.grid(row=3, column=1, padx=10, pady=10)

        self.download_entry_txtvar = tk.StringVar()
        self.download_entry = ctk.CTkEntry(
            self.tabview.tab(MANAGE_TAB_ID), placeholder_text="Your URL here",
            textvariable=self.download_entry_txtvar
        )
        self.download_entry.grid(row=3, column=2, padx=(20, 20), pady=(20, 20), sticky="nsew")



    def on_scaling_change(self, new_scaling: str):
        new_scalingf = int(new_scaling.replace("%", "")) / 100
        ctk.set_widget_scaling(new_scalingf)


    def on_save_website(self):
        raw_entry = self.download_entry_txtvar.get()

        if not validators.url(raw_entry):
            print("Invalid url!")
            return

        dialog = ctk.CTkInputDialog(
            text="Please input the name of the directory", title="Save Page"
        )
        raw_dir_name = dialog.get_input()

        if raw_dir_name == None:
            tk.messagebox.showerror("Error", "empty directory given, aborting.")
            return
        # else 

        dir_name = raw_dir_name.strip().replace(" ", "_")

        website_save_dir = os.path.join(self.config.save_dir, dir_name)

        print(f"Trying to save page {raw_entry} to {website_save_dir}")

        webd.download_site(
            raw_entry, website_save_dir
        )

        self.update_website_list()


    def on_change_save_dir_btn(self):
        options = {
            "initialdir": "./",
            "title": "Select Save Directory",
            "mustexist": True,
            "parent": self,
        }

        new_save_dir = filedialog.askdirectory(**options)

        if new_save_dir == () or new_save_dir == "":
            print("Cannot save to non existing directory")
            return

        self.config.save_dir = new_save_dir
        self.save_dir_tbox.configure(state="normal")
        self.save_dir_tbox.delete("0.0", "end")
        self.save_dir_tbox.insert("0.0", self.config.save_dir)
        self.save_dir_tbox.configure(state="disabled")
        self.update_website_list()

    def save_config(self):
        print("Writing config to path...")
        self.config.write(self.config_path)
        print("Finished.")


    def update_website_list(self):
        for btn in self.website_list:
            btn.pack_forget()

        self.website_list.clear()

        for file in glob.glob(os.path.join(self.config.save_dir, "*/index.htm*")):
            abs_path = os.path.abspath(file)

            parent_dir = os.path.dirname(abs_path)
            parent_dir_basename = os.path.basename(parent_dir)
            base_name = os.path.basename(abs_path)

            btn = ctk.CTkButton(
                self.website_list, text=os.path.join(parent_dir_basename, base_name), fg_color="transparent",
                command=lambda: webbrowser.open(abs_path)
            )
            btn.pack(pady=5)
            self.website_list.append(btn)


if __name__ == "__main__":
    app = App(os.getcwd())
    app.mainloop()
    app.save_config()

