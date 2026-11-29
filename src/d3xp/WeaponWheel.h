/*
===========================================================================

openD3 weapon wheel
Copyright (C) 2026 DarkMatter Productions

This program is free software: you can redistribute it and/or modify it under
the terms of the GNU General Public License as published by the Free Software
Foundation, either version 3 of the License, or (at your option) any later
version.

===========================================================================
*/

#ifndef __GAME_WEAPONWHEEL_H__
#define __GAME_WEAPONWHEEL_H__

/*
===============================================================================

	idWeaponWheel

	The weapon wheel: an inverted pentagram whose ten points (five tips, five
	corners of the inner pentagon, 36 degrees apart) hold the arsenal while
	_weaponWheel is held. docs/dev/weapon-wheel.md is the design record.

	Each idPlayer owns one. Only the local player's does anything: it reads its
	own usercmds, draws guis/weaponwheel.gui and sends the pick. Everything that
	both ends of a network game must agree on (the frozen view, the held-off
	attack, the pick itself) lives in idPlayer and runs from the usercmd.

	This file is the same in src/game and src/d3xp; _D3XP marks the expansion's
	differences.

===============================================================================
*/

const int WEAPONWHEEL_POINTS	= 10;
const int WEAPONWHEEL_VARIANTS	= 4;		// weapons one point can hold
const int WEAPONWHEEL_LINES		= 5;		// strokes of the star
const int WEAPONWHEEL_ARCS		= 10;		// pieces of the circle
const int WEAPONWHEEL_SLOTS		= 32;		// at least MAX_WEAPONS of either game (Player.h)
const int WEAPONWHEEL_SOFT_WIDTH	= 256;		// the soft focus copy of the scene, without depth of field
const int WEAPONWHEEL_SOFT_HEIGHT	= 128;

class idWeaponWheel {
public:
							idWeaponWheel();

	// resolves the points from the owner's def_weapon<n>; loads the GUI for the local player
	void					Init( idPlayer *owner );
	// closes without a pick and gives the world its time back
	void					Shutdown( void );

	// local player, once per new game frame, with the usercmd as it arrived
	void					Update( const usercmd_t &cmd );
	// local player, before the world renders: the soft focus
	void					RequestViewEffects( void );
	// local player, after the view and its effects
	void					Draw( void );

	bool					IsHolding( void ) const { return holding; }
	bool					IsShown( void ) const { return shown; }
	bool					IsDrawn( void ) const { return openFrac > 0.0f; }
	// drawn over the screen's centre (ui_weaponWheelOffset small enough), where the crosshair is
	bool					CoversCenter( void ) const { return openFrac > 0.0f && idMath::Fabs( wheelOffset ) < 150.0f; }
	// without the renderer's depth of field: how much the view is softened, and
	// the softened copy, drawn over the scene before the HUD (idPlayerView)
	float					SoftFocusAmount( void ) const { return softFocus; }
	void					DrawSoftFocus( void );
	// next/previous weapon while open: walks the lit point round the owned weapons
	void					Step( int direction );
	// closes without a pick (Escape, a number key, death, a cinematic)
	void					Cancel( void );

private:
	struct point_t {
		int					slots[ WEAPONWHEEL_VARIANTS ];		// weapon slots, preferred first
		int					numSlots;
		int					remembered;							// slot last taken from this point, or -1
	};

	idPlayer *				owner;
	idUserInterface *		gui;				// the style in use
	idUserInterface *		guis[ 2 ];			// the HUD style, the pentagram
	int						style;
	const idMaterial *		scratchMaterial;
	point_t					points[ WEAPONWHEEL_POINTS ];
	const idDeclEntityDef *	slotDefs[ WEAPONWHEEL_SLOTS ];
	idStr					slotIcons[ WEAPONWHEEL_SLOTS ];
	bool					slotIconWide[ WEAPONWHEEL_SLOTS ];

	// input, local
	bool					holding;			// the button is down
	bool					consumed;			// taken or cancelled; waits for the release
	bool					shown;				// the sigil is drawn
	int						holdStartMs;
	int						shownMs;
	short					lastAngles[ 2 ];
	short					lastMouse[ 2 ];		// the usercmd's running mouse counts (mx, my) last read
	idVec2					cursor;				// canvas units from the centre
	bool					stickMode;			// the controller's stick points
	idVec2					aim;				// the stick's own tilt, canvas units from the centre
	bool					aimLive;			// the stick is past its threshold this frame
	idVec2					dot;				// the cursor dot as drawn, eased towards the aim
	int						dotMs;				// when the dot last moved, or 0 to place it at once
	bool					attackWasDown;
	int						lit;				// lit point, or -1
	int						steppedSlot;		// slot the step put on the lit point, or -1
	int						loggedWeapon;		// g_weaponWheelDebug: the weapon in hand last logged

	// presentation, real time
	int						lastDrawMs;
	float					openFrac;
	float					heat[ WEAPONWHEEL_POINTS ];
	float					timeScale;			// single player world speed applied
	float					takeFlash;
	int						takePoint;
	int						litStartMs[ WEAPONWHEEL_POINTS ];	// when each point last lit
	float					softFocus;
	float					wheelOffset;		// canvas units right of the centre
	idHashTable<float>		publishedFloats[ 2 ];	// per style: the value each key last got
	idHashTable<idStr>		publishedStrings[ 2 ];
	bool					loggedFocus;

	void					Resolve( void );
	void					SelectStyle( void );
	void					PlaySound( int which, int channel );
	void					Light( int point, int nowMs );
	void					Open( int nowMs );
	void					Finish( bool take );
	void					Take( int point );

	bool					SlotOwned( int slot ) const;
	bool					SlotUsable( int slot ) const;
	bool					SlotHasAmmo( int slot ) const;
	int						SlotRounds( int slot ) const;
	int						PickForPoint( int point ) const;
	int						ShownSlotForPoint( int point ) const;
	int						PointForDirection( float x, float y ) const;
	float					CursorRim( void ) const;
	float					CursorDeadZone( void ) const;
	void					BoundCursor( void );

	void					ApplyTimeScale( float scale );
	void					UpdateGui( int nowMs );
	void					SetColor( const char *key, float r, float g, float b, float a );
	// state writes that skip a value the GUI already holds (each write is also
	// forwarded to the retained document that draws the wheel, when one does)
	void					PublishFloat( const char *key, float value );
	void					PublishString( const char *key, const char *value );
};

#endif /* !__GAME_WEAPONWHEEL_H__ */
