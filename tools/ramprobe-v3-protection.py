#!/usr/bin/env python3

import sys
from pathlib import Path

root = Path(sys.argv[1])

def replace_once(path, old, new):
    p = root / path
    text = p.read_text()
    if text.count(old) != 1:
        raise RuntimeError(f"Unexpected source: {path}")
    p.write_text(text.replace(old, new, 1))
    print(f"PATCHED: {path}")

# UFS: allow only selected SCSI commands.
replace_once(
    "drivers/ufs/core/ufshcd.c",
    "\tstruct ufs_hw_queue *hwq = NULL;\n\n"
    "\tswitch (hba->ufshcd_state) {",
    """	struct ufs_hw_queue *hwq = NULL;

	/* CPH2451 diagnostic RAM probe: SCSI read-only allowlist. */
	if (cmd->sc_data_direction == DMA_TO_DEVICE ||
        cmd->sc_data_direction == DMA_BIDIRECTIONAL)
        goto ramprobe_blocked;

    switch (cmd->cmnd[0]) {
	case TEST_UNIT_READY:
	case REQUEST_SENSE:
	case INQUIRY:
	case READ_CAPACITY:
	case START_STOP:
        if (cmd->device->lun == 49488 &&
            cmd->sc_data_direction == DMA_NONE)
            break;
        goto ramprobe_blocked;
    case SERVICE_ACTION_IN_16:
        if ((cmd->cmnd[1] & 0x1f) == 0x10 &&
            cmd->sc_data_direction == DMA_FROM_DEVICE)
            break;
        goto ramprobe_blocked;
	case REPORT_LUNS:
	case MODE_SENSE:
	case MODE_SENSE_10:
	case READ_6:
	case READ_10:
	case READ_12:
	case READ_16:
		break;
	default:
    ramprobe_blocked:
		pr_warn_ratelimited("RAMPROBE_RO: blocked SCSI opcode 0x%02x\\n",
				    cmd->cmnd[0]);
		set_host_byte(cmd, DID_ERROR);
		scsi_done(cmd);
		return 0;
	}

	switch (hba->ufshcd_state) {"""
)

# Force SCSI disks to remain read-only.
replace_once(
    "drivers/scsi/sd.c",
    "\tset_disk_ro(sdkp->disk, 0);\n"
    "\tif (sdp->skip_ms_page_3f) {",
    """	sdkp->write_prot = 1;
	set_disk_ro(sdkp->disk, 1);
	return;

	if (sdp->skip_ms_page_3f) {"""
)

# Prevent BLKROSET from clearing read-only protection.
replace_once(
    "block/ioctl.c",
    "\tif (bdev->bd_disk->fops->set_read_only) {",
    """	if (!n)
		return -EPERM;

	if (bdev->bd_disk->fops->set_read_only) {"""
)

# Reject non-read BIO operations in this diagnostic kernel.
replace_once(
    "block/blk-core.c",
    "\tbio_check_ro(bio);",
    """	if (bio_op(bio) != REQ_OP_READ)
		goto end_io;

	bio_check_ro(bio);"""
)

print("RAM Probe v3 protection patch applied.")
