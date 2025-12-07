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
import typing
from typing import Optional

import webbrowser

from tkinter import filedialog
from tkinter import simpledialog
import pathlib
from pathlib import Path
import shutil


import configparser as confparser

import sqlite3

from site_db import SiteDB, TagInfo

ctk.set_appearance_mode("System")
ctk.set_default_color_theme("blue")

APP_NAME = "Offline Website Manager"

LOGO_PATH = os.path.join(
    os.getcwd(), "owm_icon.png"
)

class TagWidget:
    btn: ctk.CTkButton

    def __init__(self, root, text: str, command=None) -> None:
        self.btn = ctk.CTkButton(
            root, text=text, width=0, command=command, fg_color = "#cd8f61"
        )
    
    def pack(self, side=None, padx=None, pady=None) -> None:
        pady = pady if pady else 0

        self.btn.pack(side=side, padx=padx, pady=pady)

    def forget(self) -> None:
        self.btn.pack_forget()

class SiteWidget:
    abs_path: str
    btn: ctk.CTkButton
    label: ctk.CTkLabel
    tags: list[TagInfo]

    def __init__(self, root, site_name_id: str, tags=None,
                 on_open=None, on_delete=None, on_bind_tag=None) -> None:
        self.on_bind_tag = on_bind_tag

        self.frame = ctk.CTkFrame(root)
        self.frame.grid_columnconfigure(1, weight=1)
    
        self.label = ctk.CTkLabel(
            self.frame, text=site_name_id, justify="left"
        )

        self.tags = tags if tags else []
        self.tag_widgets = []
        self.tag_list = ctk.CTkFrame(self.frame, height=40, corner_radius=20)

        for tag in self.tags:
            tag_widget: TagWidget = TagWidget(self.tag_list, tag.name)
            self.tag_widgets.append(tag_widget)
        
        self.bind_tag_btn = ctk.CTkButton(
            self.frame, text="Bind Tag", width=0,
            command=(lambda: on_bind_tag(site_name_id)) if on_bind_tag is not None else None
        )

        self.dlt_btn = ctk.CTkButton(
            self.frame, text="Del", width=0, command=on_delete
        )

        self.open_btn = ctk.CTkButton(
            self.frame, text="Open", width=0,
            command=on_open
        )
    
    def pack(self, pady = None) -> None:
        pady = pady if pady else 0

        self.frame.pack(pady=pady, expand = True, fill="both")
        self.label.grid(row=0, column=0, padx=10)
        self.tag_list.grid(row=0, column=1, padx=10, sticky="ew")

        for tag_widget in self.tag_widgets:
            tag_widget.pack(side = tk.LEFT, padx=10)

        self.bind_tag_btn.grid(row=0, column=4, padx=10)
        self.dlt_btn.grid(row=0, column=2, padx=10)
        self.open_btn.grid(row=0, column=3, padx=10)

    
    def forget(self) -> None:
        self.frame.pack_forget()

SITE_METADATA_NAME = ".sitemeta"

class SiteMetadata:
    def __init__(self, metadata_path: str):
        self.__parser = confparser.ConfigParser()
        if os.path.exists(metadata_path) is False:
            print(f"Failed to load site metadata at dir(metadata file does not exist): {metadata_path}")
            return
        # else

        self.__parser.read(metadata_path)

    @property
    def site_name(self) -> str:
        return self.__parser["DEFAULT"]["site_name"]

    @property
    def relative_open_path(self) -> str:
        return self.__parser["DEFAULT"]["relative_open_path"]

    def write_default(site_base_dir: str, site_name: str, relative_open_path: str):
        if os.path.exists(site_base_dir) is False:
            print("Failed to create site metadata at dir(Directory does not exist): " + site_base_dir)
            return False
        # else create
        
        metadata_path = os.path.join(site_base_dir, SITE_METADATA_NAME)
        with open(metadata_path, 'w') as config_file:
            parser = confparser.ConfigParser()
            
            parser["DEFAULT"] = {
                "site_name": site_name,
                "relative_open_path": relative_open_path
            }
            parser.write(config_file)

        return True

class ConfigManager:
    def __init__(self):
        self.__parser = confparser.ConfigParser()

    # loads or initializes a config
    def load_or_init(self, path: str):
        if os.path.exists(path) is False:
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
    def __init__(self, save_dir) -> None:
        super().__init__()

        self.db = SiteDB("site.db")
        print("Read from sqlite3 db: site.db")

        self.config_path = os.path.join(os.getcwd(), "config.ini")

        self.config = ConfigManager()
        self.config.load_or_init(self.config_path)

        self.website_list = []
        self.tag_list = []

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
        self.tabview.tab(MANAGE_TAB_ID).grid_rowconfigure((0, 3), weight=1)

        self.website_list_frame = ctk.CTkScrollableFrame(
            self.tabview.tab(MANAGE_TAB_ID),
            label_text = "website list"
        )

        self.website_list_frame.grid(row=0, column=0, columnspan=3, padx=(20, 0), pady=(20, 0), sticky="nsew")

        self.download_website_btn = ctk.CTkButton(
            self.tabview.tab(MANAGE_TAB_ID),
            text="Download Website", command=self.on_download_website
        )

        self.download_website_btn.grid(row=1, column=2, padx=10, pady=10)
        self.update_website_list()

        self.tags_list_frame = ctk.CTkScrollableFrame(
            self.tabview.tab(MANAGE_TAB_ID),
            label_text = "tags"
        )
        self.tags_list_frame.grid(row=2, column=0, columnspan=3, padx=(20, 0), sticky="nsew")

        self.tag_actions_frame = ctk.CTkFrame(
            self.tabview.tab(MANAGE_TAB_ID)
        )
        self.tag_actions_frame.grid(row=3, column=0, columnspan=3, padx=20, sticky="ns")

        self.add_tag_btn = ctk.CTkButton(
            self.tag_actions_frame,
            text="Add New", command=self.on_add_tag
        )

        self.rename_tag_btn = ctk.CTkButton(
            self.tag_actions_frame,
            text="Rename", command=self.on_rename_tag
        )

        self.rm_tag_btn = ctk.CTkButton(
            self.tag_actions_frame,
            text="Remove", command=self.on_remove_tag
        )

        self.add_tag_btn.pack(side=tk.LEFT, padx=10)
        self.rm_tag_btn.pack(side=tk.LEFT, padx=10)
        self.rename_tag_btn.pack(side=tk.LEFT, padx=10)

        self.update_tags_list()


    def close(self) -> None:
        self.save_config()
        self.db.close()
        print("closed database.")


    def on_scaling_change(self, new_scaling: str) -> None:
        new_scalingf = int(new_scaling.replace("%", "")) / 100
        ctk.set_widget_scaling(new_scalingf)

    def on_add_tag(self) -> None:
        dialog = ctk.CTkInputDialog(text="Type the tag to add:", title="Add Tag")
        raw_entry = dialog.get_input()

        try:
            self.db.add_tag(raw_entry)
            self.db.commit()
            self.update_tags_list()

        except sqlite3.Error as er:
            tk.messagebox.showerror("Invalid Entry", "Cannot add tag due to error: " + er)


    def on_rename_tag(self) -> None:
        dialog = ctk.CTkInputDialog(text="Type the tag to rename:", title="Rename Tag")
        old_tag = dialog.get_input()

        dialog = ctk.CTkInputDialog(text="Type the new tag name:", title="Rename Tag")
        new_tag = dialog.get_input()

        if self.db.rename_tag_by_name(old_tag, new_tag) is False:
            tk.messagebox.showerror("Invalid Tag Name", f"Cannot rename the tag: {old_tag}. Such tag does not exist.")
        else:
            self.db.commit()
            self.update_tags_list()
            self.update_website_list()


    def on_remove_tag(self) -> None:
        dialog = ctk.CTkInputDialog(text="Type the tag to remove:", title="Remove Tag")
        raw_tag_name = dialog.get_input()

        id = self.db.get_tag_id_by_name(raw_tag_name)

        if id is None:
            tk.messagebox.showerror("Cannot Find Tag", f"Cannot find tag of said name: {raw_tag_name}")
            return
        # else

        err = self.db.remove_tag_by_id(id)
        if err:
            print(err)

        self.db.commit()
        self.update_tags_list()
        self.update_website_list()


    def on_download_website(self) -> None:
        dialog = ctk.CTkInputDialog(text="Type the site url:", title="Download Website")
        raw_entry = dialog.get_input()

        if not validators.url(raw_entry):
            tk.messagebox.showerror("Invalid Entry", "URL is invalid, please follow format: http[s]://mywebsite.xxx/")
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
        index_htmls = glob.glob(os.path.join(website_save_dir, "**/index.htm*"), recursive=True)
        relative_open_path = None

        if len(index_htmls) == 0:
            other_htmls = glob.glob(os.path.join(website_save_dir, "**/*.htm*"), recursive=True)

            if len(other_htmls) == 0:
                tk.messagebox.showerror("Cannot Find HTML", "Cannot find initial html file to open")
            else:
                relative_open_path = other_htmls[0]
        else:
            relative_open_path = index_htmls[0]

        print(f"Found relative open path: {relative_open_path}")

        # add a metadata file here in the directory for easier management
        SiteMetadata.write_default(website_save_dir, dir_name, relative_open_path)

        self.update_website_list()


    def on_change_save_dir_btn(self) -> None:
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

    def save_config(self) -> None:
        print("Writing config to path...")
        self.config.write(self.config_path)
        print("Finished.")
    

    def update_website_list(self) -> None:
        for site_widget in self.website_list:
            site_widget.forget()

        self.website_list.clear()

        for conf_file in glob.glob(os.path.join(self.config.save_dir, f"**/{SITE_METADATA_NAME}"), recursive = True):
            meta: SiteMetadata = SiteMetadata(conf_file)

            def on_delete():
                parent_dir = pathlib.Path(conf_file).parent.absolute()

                is_ok: bool = tk.messagebox.askokcancel("Delete Site", f"Really delete site with directory {parent_dir}?")
                if is_ok == False:
                    return
                # else
                
                site_widget.forget()

                shutil.rmtree(parent_dir)
                self.update_website_list()

            def on_bind_tag(site_name_id: str):
                dialog = ctk.CTkInputDialog(text="Type the tag to bind to:", title="Bind Tag")
                raw_tag_name = dialog.get_input()

                id = self.db.get_tag_id_by_name(raw_tag_name)

                if id is None:
                    tk.messagebox.showerror("No Tag", f"The tag of name: {raw_tag_name} does not exist.")
                    return
                # else

                err = self.db.add_tag_to_site(id, site_name_id)
                self.db.commit()

                self.update_website_list()

                if err: print(err)


            tags: list[TagInfo] = self.db.get_tags_by_site_name(meta.site_name)

            site_widget = SiteWidget(
                self.website_list_frame, meta.site_name, on_delete=on_delete, tags=tags,
                on_open=lambda: webbrowser.open(meta.relative_open_path),
                on_bind_tag=on_bind_tag
            )

            site_widget.pack(pady=5)
            self.website_list.append(site_widget)

    def update_tags_list(self) -> None:
        tags = self.db.get_all_tags()

        for tag_widget in self.tag_list:
            tag_widget.forget()

        self.tag_list.clear()

        for tag in tags:
            tag_widget = TagWidget(
                self.tags_list_frame, tag.name
            )

            tag_widget.pack(pady=5)
            self.tag_list.append(tag_widget)


if __name__ == "__main__":
    app = App(os.getcwd())
    app.mainloop()
    app.close()

